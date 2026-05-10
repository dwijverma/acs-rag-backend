from fastapi import APIRouter, File, Header, HTTPException, UploadFile

from app.services.ingestion_service import IngestionService

router = APIRouter(prefix="/ingest", tags=["ingestion"])


@router.post("")
async def ingest_file(
    file: UploadFile = File(...),
    x_user_email: str | None = Header(default=None),
):
    try:
        return await IngestionService().ingest(file, user_email=x_user_email)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
