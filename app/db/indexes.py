from app.db.collections import ASSETS, CHUNKS, DOCUMENTS, INGESTION_JOBS, QUERY_TRACES, USERS
from app.db.mongo import get_database


async def ensure_indexes() -> None:
    db = get_database()
    await db[USERS].create_index("email", unique=True)
    await db[DOCUMENTS].create_index([("status", 1), ("uploaded_at", -1)])
    await db[CHUNKS].create_index("chunk_id", unique=True)
    await db[CHUNKS].create_index("document_id")
    await db[CHUNKS].create_index([("text", "text"), ("document_name", "text")])
    await db[ASSETS].create_index("document_id")
    await db[ASSETS].create_index("chunk_id")
    await db[QUERY_TRACES].create_index("created_at")
    await db[QUERY_TRACES].create_index("user_email")
    await db[INGESTION_JOBS].create_index([("status", 1), ("started_at", -1)])
