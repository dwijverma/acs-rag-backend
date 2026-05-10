from fastapi import APIRouter, HTTPException

from app.models.common import DocumentStatus
from app.repositories.documents import AssetRepository, ChunkRepository, DocumentRepository

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("")
async def list_documents(limit: int = 100):
    return await DocumentRepository().list(
        {"status": {"$ne": DocumentStatus.DELETED.value}},
        limit=limit,
        sort=[("uploaded_at", -1)],
    )


@router.get("/{document_id}")
async def get_document(document_id: str):
    document = await DocumentRepository().get(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.delete("/{document_id}")
async def delete_document(document_id: str):
    document = await DocumentRepository().soft_delete(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"status": "deleted", "document_id": document_id}


@router.get("/{document_id}/chunks")
async def list_document_chunks(document_id: str, limit: int = 100):
    chunks = await ChunkRepository().list_by_document(document_id, limit=limit)
    for chunk in chunks:
        chunk.pop("embedding", None)
    return chunks


@router.get("/{document_id}/assets")
async def list_document_assets(document_id: str, limit: int = 100):
    assets = await AssetRepository().list_by_document(document_id, limit=limit)
    for asset in assets:
        asset.pop("data_base64", None)
    return assets
