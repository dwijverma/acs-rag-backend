from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MongoModel(BaseModel):
    id: str | None = Field(default=None, alias="_id")

    model_config = {
        "populate_by_name": True,
        "arbitrary_types_allowed": True,
    }


class DocumentStatus(str, Enum):
    PROCESSING = "processing"
    ACTIVE = "active"
    FAILED = "failed"
    CORRUPT = "corrupt"
    DELETED = "deleted"


class JobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class AssetType(str, Enum):
    IMAGE = "image"
    TABLE = "table"


class UserRole(str, Enum):
    ADMIN = "admin"
    EMPLOYEE = "employee"


JsonDict = dict[str, Any]
