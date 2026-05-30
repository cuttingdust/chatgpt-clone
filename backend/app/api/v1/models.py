from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.models.user import User
from app.services import admin_model_service, model_registry

router = APIRouter(prefix="/models", tags=["models"])


@router.get("")
async def list_available_models(_user: User = Depends(get_current_user)) -> dict:
    """Return the catalog of usable LLM models for the current user.

    Fields per item:
      - id: LiteLLM model string (sent to backend on chat)
      - label / description / provider / context_window / supports_reasoning
      - available: false → UI should disable / grey out
      - mock: true → currently routed through mock backend (no real key)
    """
    disabled = await admin_model_service.get_disabled_model_ids()
    models = model_registry.list_models()
    for m in models:
        if m["id"] in disabled:
            m["available"] = False
    return {
        "default": model_registry.default_model_id(),
        "models": models,
    }
