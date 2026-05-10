from fastapi import APIRouter

from app.repositories.traces import QueryTraceRepository

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary")
async def analytics_summary():
    return await QueryTraceRepository().summary()


@router.get("/traces")
async def recent_traces(limit: int = 50):
    traces = await QueryTraceRepository().recent(limit=limit)
    for trace in traces:
        trace.pop("final_context", None)
    return traces


@router.get("/traces/{trace_id}")
async def trace_detail(trace_id: str):
    return await QueryTraceRepository().get(trace_id)
