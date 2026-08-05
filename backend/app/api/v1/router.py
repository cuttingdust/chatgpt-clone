from fastapi import APIRouter

from app.api.v1.admin import router as admin_users_router
from app.api.v1.admin_api_keys import router as admin_api_keys_router
from app.api.v1.admin_audit import router as admin_audit_router
from app.api.v1.admin_billing import router as admin_billing_router
from app.api.v1.admin_compliance import router as admin_compliance_router
from app.api.v1.admin_models import router as admin_models_router
from app.api.v1.admin_providers import router as admin_providers_router
from app.api.v1.admin_usage import router as admin_usage_router
from app.api.v1.auth import router as auth_router
from app.api.v1.conversations import router as conversations_router
from app.api.v1.images import router as images_router
from app.api.v1.knowledge_bases import router as knowledge_bases_router
from app.api.v1.me import router as me_router
from app.api.v1.me_compliance import router as me_compliance_router
from app.api.v1.models import router as models_router
from app.api.v1.speech import router as speech_router
from app.api.v1.uploads import router as uploads_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(admin_users_router)
api_router.include_router(admin_compliance_router)
api_router.include_router(admin_models_router)
api_router.include_router(admin_providers_router)
api_router.include_router(admin_api_keys_router)
api_router.include_router(admin_usage_router)
api_router.include_router(admin_audit_router)
api_router.include_router(admin_billing_router)
api_router.include_router(auth_router)
api_router.include_router(conversations_router)
api_router.include_router(knowledge_bases_router)
api_router.include_router(me_router)
api_router.include_router(me_compliance_router)
api_router.include_router(models_router)
api_router.include_router(uploads_router)
api_router.include_router(speech_router)
api_router.include_router(images_router)
