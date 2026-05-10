from datetime import datetime, timezone

from bson import ObjectId

from app.db.collections import ASSETS, CHUNKS, DOCUMENTS, INGESTION_JOBS
from app.db.mongo import get_database
from app.models.common import DocumentStatus
from app.repositories.base import MongoRepository, serialize_doc


class DocumentRepository(MongoRepository):
    def __init__(self):
        super().__init__(get_database()[DOCUMENTS])

    async def mark_status(self, document_id: str, status: DocumentStatus, **fields):
        fields["status"] = status.value
        fields["updated_at"] = datetime.now(timezone.utc)
        return await self.update(document_id, fields)

    async def soft_delete(self, document_id: str):
        return await self.mark_status(document_id, DocumentStatus.DELETED)


class ChunkRepository(MongoRepository):
    def __init__(self):
        super().__init__(get_database()[CHUNKS])

    async def insert_many(self, chunks: list[dict]):
        if not chunks:
            return []
        await self.collection.insert_many(chunks)
        return chunks

    async def list_by_document(self, document_id: str, limit: int = 500):
        return await self.list({"document_id": document_id, "status": {"$ne": "deleted"}}, limit)

    async def vector_search(self, embedding: list[float], index_name: str, limit: int = 8):
        pipeline = [
            {
                "$vectorSearch": {
                    "index": index_name,
                    "path": "embedding",
                    "queryVector": embedding,
                    "numCandidates": max(limit * 10, 50),
                    "limit": limit,
                    "filter": {"status": "active"},
                }
            },
            {
                "$project": {
                    "score": {"$meta": "vectorSearchScore"},
                    "chunk_id": 1,
                    "document_id": 1,
                    "document_name": 1,
                    "text": 1,
                    "assets": 1,
                    "metadata": 1,
                }
            },
        ]
        return [serialize_doc(doc) async for doc in self.collection.aggregate(pipeline)]

    async def text_search(self, query: str, limit: int = 8):
        cursor = self.collection.find(
            {"$text": {"$search": query}, "status": "active"},
            {
                "score": {"$meta": "textScore"},
                "chunk_id": 1,
                "document_id": 1,
                "document_name": 1,
                "text": 1,
                "assets": 1,
                "metadata": 1,
            },
        ).sort([("score", {"$meta": "textScore"})]).limit(limit)
        return [serialize_doc(doc) async for doc in cursor]


class AssetRepository(MongoRepository):
    def __init__(self):
        super().__init__(get_database()[ASSETS])

    async def list_by_document(self, document_id: str, limit: int = 500):
        return await self.list({"document_id": document_id}, limit)


class IngestionJobRepository(MongoRepository):
    def __init__(self):
        super().__init__(get_database()[INGESTION_JOBS])

    async def set_status(self, job_id: str, status: str, current_step: str, **fields):
        fields["status"] = status
        fields["current_step"] = current_step
        if status in {"completed", "failed"}:
            fields["completed_at"] = datetime.now(timezone.utc)
        return await self.update(job_id, fields)


async def hard_delete_document_data(document_id: str) -> None:
    db = get_database()
    object_id = ObjectId(document_id) if ObjectId.is_valid(document_id) else document_id
    await db[CHUNKS].delete_many({"document_id": document_id})
    await db[ASSETS].delete_many({"document_id": document_id})
    await db[DOCUMENTS].delete_one({"_id": object_id})
