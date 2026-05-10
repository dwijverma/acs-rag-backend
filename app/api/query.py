from fastapi import APIRouter, Body, Header, HTTPException, Query

from app.models.api import QueryRequest, QueryResponse
from app.services.retrieval_service import get_retrieval_service

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
async def query_route(
    payload: QueryRequest | None = Body(default=None),
    user_input: str | None = Query(default=None),
    x_user_id: str | None = Header(default=None),
    x_user_email: str | None = Header(default=None),
):
    candidates = []
    if payload and payload.user_input:
        candidates.append(payload.user_input)
    if user_input:
        candidates.append(user_input)

    question = next(
        (
            value.strip()
            for value in candidates
            if value.strip().lower() not in {"string", "user_input"}
        ),
        None,
    )
    if not question:
        raise HTTPException(status_code=422, detail="user_input is required")
    user_id = payload.user_id if payload and payload.user_id else x_user_id
    user_email = payload.user_email if payload and payload.user_email else x_user_email
    result = await get_retrieval_service().answer_query(
        query=question,
        user_id=user_id,
        user_email=user_email,
    )
    return result
