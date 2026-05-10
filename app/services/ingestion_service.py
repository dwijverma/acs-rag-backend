from datetime import datetime, timezone

from fastapi import UploadFile

from app.core.config import get_settings
from app.models.common import AssetType, DocumentStatus, JobStatus
from app.models.domain import AssetRecord, DocumentRecord, IngestionJobRecord
from app.repositories.documents import (
    AssetRepository,
    ChunkRepository,
    DocumentRepository,
    IngestionJobRepository,
)
from app.repositories.users import UserRepository
from app.services.chunking_service import build_sections, chunk_blocks
from app.services.embedding_service import get_embedding_service
from app.services.ingestion_logger import IngestionLog
from app.services.llm_service import get_llm_service
from app.services.parser_service import BlockType, ParsedBlock, parse_document


class IngestionService:
    def __init__(self):
        self.settings = get_settings()

    async def ingest(self, file: UploadFile, user_email: str | None = None) -> dict:
        log = IngestionLog(file.filename or "uploaded-document")
        document_repo = DocumentRepository()
        job_repo = IngestionJobRepository()
        asset_repo = AssetRepository()
        chunk_repo = ChunkRepository()
        user = await UserRepository().upsert_from_email(user_email)

        job = await job_repo.create(
            IngestionJobRecord(
                filename=file.filename or "uploaded-document",
                status=JobStatus.PROCESSING,
                current_step="reading_upload",
                log_path=str(log.path),
                created_by=user_email,
            ).model_dump(mode="python")
        )
        job_id = job["_id"]

        document = None
        try:
            content = await file.read()
            max_bytes = self.settings.max_upload_mb * 1024 * 1024
            if len(content) > max_bytes:
                raise ValueError(f"Upload exceeds {self.settings.max_upload_mb} MB")

            log.write("upload_read", bytes=len(content), content_type=file.content_type)
            document = await document_repo.create(
                DocumentRecord(
                    filename=file.filename or "uploaded-document",
                    content_type=file.content_type,
                    uploaded_by=user["email"] if user else user_email,
                    metadata={"ingestion_job_id": job_id},
                ).model_dump(mode="python")
            )
            document_id = document["_id"]
            await job_repo.update(job_id, {"document_id": document_id, "current_step": "parsing"})

            blocks = await parse_document(document["filename"], content)
            log.write(
                "parsed",
                blocks=len(blocks),
                images=sum(1 for block in blocks if block.block_type == BlockType.IMAGE),
                tables=sum(1 for block in blocks if block.block_type == BlockType.TABLE),
            )

            await self._caption_blocks(blocks, log)

            await job_repo.update(job_id, {"current_step": "storing_assets"})
            asset_refs = await self._store_assets(document_id, blocks, asset_repo, log)
            self._replace_image_markers(blocks, asset_refs)

            sections = build_sections(blocks)
            chunks = chunk_blocks(document_id, document["filename"], sections)
            log.write("chunked", sections=len(sections), chunks=len(chunks))

            await job_repo.update(job_id, {"current_step": "embedding_chunks"})
            embeddings = get_embedding_service().embed_documents([chunk["text"] for chunk in chunks])
            for chunk, embedding in zip(chunks, embeddings):
                chunk["embedding"] = embedding
                chunk["status"] = DocumentStatus.ACTIVE.value
                chunk["created_at"] = datetime.now(timezone.utc)
                chunk["updated_at"] = datetime.now(timezone.utc)
                chunk["metadata"] = {
                    "embedding_model": self.settings.embedding_model,
                    "embedding_dimension": len(embedding),
                }

            await job_repo.update(job_id, {"current_step": "writing_chunks"})
            await chunk_repo.insert_many(chunks)

            await document_repo.mark_status(
                document_id,
                DocumentStatus.ACTIVE,
                chunk_count=len(chunks),
                asset_count=len(asset_refs),
                health={"status": "healthy", "checked_at": datetime.now(timezone.utc)},
            )
            await job_repo.set_status(
                job_id,
                JobStatus.COMPLETED.value,
                "completed",
                stats={
                    "blocks": len(blocks),
                    "chunks": len(chunks),
                    "assets": len(asset_refs),
                },
            )
            log.write("completed", document_id=document_id, chunks=len(chunks), assets=len(asset_refs))
            return {"job_id": job_id, "document_id": document_id, "status": "completed"}

        except Exception as exc:
            log.exception("failed", exc)
            if document:
                await document_repo.mark_status(document["_id"], DocumentStatus.FAILED, health={"error": str(exc)})
            await job_repo.set_status(job_id, JobStatus.FAILED.value, "failed", error_message=str(exc))
            raise

    async def _caption_blocks(self, blocks: list[ParsedBlock], log: IngestionLog) -> None:
        llm = get_llm_service()
        context = "\n".join(block.content for block in blocks if block.block_type == BlockType.TEXT)[:6000]

        for block in blocks:
            if block.block_type == BlockType.TABLE:
                prompt = (
                    "Write a concise technical caption for this SOP table.\n\n"
                    f"Context:\n{context}\n\nTable:\n{block.content}"
                )
                try:
                    block.caption = await llm.caption_table(prompt)
                except Exception as exc:
                    log.write("table_caption_failed", block_index=block.elem_index, error=str(exc))
                    block.caption = ""

            if block.block_type == BlockType.IMAGE and block.image_base64:
                prompt = (
                    "Describe this SOP image objectively. Include visible labels and explain "
                    "how it relates to the surrounding procedure if possible."
                )
                try:
                    block.caption = await llm.caption_image(
                        prompt, block.image_base64, block.mime_type or "image/png"
                    )
                except Exception as exc:
                    log.write("image_caption_failed", block_index=block.elem_index, error=str(exc))
                    block.caption = ""

    async def _store_assets(
        self,
        document_id: str,
        blocks: list[ParsedBlock],
        asset_repo: AssetRepository,
        log: IngestionLog,
    ) -> dict[str, dict]:
        refs = {}
        for block in blocks:
            if block.block_type != BlockType.IMAGE or not block.image_base64:
                continue
            record = AssetRecord(
                document_id=document_id,
                asset_type=AssetType.IMAGE,
                filename=f"{block.image_id}.{block.image_format or 'png'}",
                mime_type=block.mime_type or "image/png",
                data_base64=block.image_base64,
                caption=block.caption,
                page_index=block.page_index,
                block_index=block.elem_index,
                size_bytes=block.metadata.get("size_bytes"),
            )
            created = await asset_repo.create(record.model_dump(mode="python"))
            refs[block.image_id or created["_id"]] = created
            log.write("asset_stored", asset_id=created["_id"], source_image_id=block.image_id)
        return refs

    def _replace_image_markers(self, blocks: list[ParsedBlock], asset_refs: dict[str, dict]) -> None:
        for block in blocks:
            if block.block_type != BlockType.IMAGE:
                continue
            asset = asset_refs.get(block.image_id or "")
            if asset:
                block.content = f"[asset:{asset['_id']}]"
                block.metadata["asset_id"] = asset["_id"]
