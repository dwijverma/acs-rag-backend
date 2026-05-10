from datetime import datetime, timezone

from app.db.collections import USERS
from app.db.mongo import get_database
from app.models.domain import User
from app.repositories.base import MongoRepository, serialize_doc


class UserRepository(MongoRepository):
    def __init__(self):
        super().__init__(get_database()[USERS])

    async def upsert_from_email(
        self,
        email: str | None,
        name: str | None = None,
        microsoft_id: str | None = None,
    ) -> dict | None:
        if not email:
            return None
        normalized_email = email.strip().lower()
        now = datetime.now(timezone.utc)
        existing = await self.collection.find_one({"email": normalized_email})
        if existing:
            await self.collection.update_one(
                {"_id": existing["_id"]},
                {"$set": {"last_login_at": now}},
            )
            return serialize_doc(await self.collection.find_one({"_id": existing["_id"]}))

        user = User(
            email=normalized_email,
            name=name,
            microsoft_id=microsoft_id,
            last_login_at=now,
        )
        return await self.create(user.model_dump(mode="python"))
