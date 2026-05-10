from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorCollection


def serialize_doc(document: dict[str, Any] | None) -> dict[str, Any] | None:
    if document is None:
        return None
    document["_id"] = str(document["_id"])
    return document


class MongoRepository:
    def __init__(self, collection: AsyncIOMotorCollection):
        self.collection = collection

    async def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        result = await self.collection.insert_one(payload)
        created = await self.collection.find_one({"_id": result.inserted_id})
        return serialize_doc(created)

    async def get(self, document_id: str) -> dict[str, Any] | None:
        if not ObjectId.is_valid(document_id):
            return None
        return serialize_doc(await self.collection.find_one({"_id": ObjectId(document_id)}))

    async def update(self, document_id: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        if not ObjectId.is_valid(document_id):
            return None
        await self.collection.update_one({"_id": ObjectId(document_id)}, {"$set": payload})
        return await self.get(document_id)

    async def list(self, filter_query=None, limit: int = 100, sort=None) -> list[dict[str, Any]]:
        filter_query = filter_query or {}
        cursor = self.collection.find(filter_query)
        if sort:
            cursor = cursor.sort(sort)
        cursor = cursor.limit(limit)
        return [serialize_doc(doc) async for doc in cursor]
