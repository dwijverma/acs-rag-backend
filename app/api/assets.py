import base64

from fastapi import APIRouter, HTTPException, Response

from app.repositories.documents import AssetRepository

router = APIRouter(prefix="/assets", tags=["assets"])


@router.get("/{asset_id}")
async def get_asset(asset_id: str):
    asset = await AssetRepository().get(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    data = base64.b64decode(asset["data_base64"])
    return Response(content=data, media_type=asset.get("mime_type", "image/png"))


@router.get("/{asset_id}/metadata")
async def get_asset_metadata(asset_id: str):
    asset = await AssetRepository().get(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    asset.pop("data_base64", None)
    return asset
