"""Text-to-image API (Phase 5.B)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.image import ImageGenerateRequest, ImageGenerateResponse
from app.services import image_gen_service

router = APIRouter(prefix="/images", tags=["images"])


@router.post(
    "/generate",
    response_model=ImageGenerateResponse,
    summary="Generate image from prompt (DALL·E or mock)",
)
async def generate_image(
    payload: ImageGenerateRequest,
    user: User = Depends(get_current_user),
):
    _ = user
    try:
        result = await image_gen_service.generate_image(payload.prompt)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return ImageGenerateResponse(
        url=result.url,
        prompt=result.prompt,
        mock=result.mock,
        object_key=result.object_key,
    )
