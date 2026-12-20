from fastapi import APIRouter

from app.api.v1.ai import router as ai_router
from app.api.v1.assistant import router as assistant_router
from app.api.v1.operations import router as operations_router
from app.api.v1.auth import router as auth_router
from app.api.v1.development import router as development_router
from app.api.v1.domain_learning import router as domain_learning_router
from app.api.v1.github_deploy import router as github_deploy_router
from app.api.v1.imports import router as imports_router
from app.api.v1.intelligence import router as intelligence_router
from app.api.v1.knowledge_domains import router as knowledge_domains_router
from app.api.v1.learning import router as learning_router
from app.api.v1.memory import router as memory_router
from app.api.v1.nlsa import router as nlsa_router
from app.api.v1.persona_bots_devices import router as persona_bots_devices_router
from app.api.v1.platform_auth import router as platform_auth_router
from app.api.v1.passkeys import router as passkey_router
from app.api.v1.plugins_integrations import router as plugins_integrations_router
from app.api.v1.prediction import router as prediction_router
from app.api.v1.system import router as system_router
from app.api.v1.training import router as training_router
from app.api.v1.voice import router as voice_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(system_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(intelligence_router)
api_v1_router.include_router(memory_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(assistant_router)
api_v1_router.include_router(operations_router)
api_v1_router.include_router(passkey_router)
api_v1_router.include_router(imports_router)
api_v1_router.include_router(training_router)
api_v1_router.include_router(development_router)
api_v1_router.include_router(github_deploy_router)
api_v1_router.include_router(learning_router)
api_v1_router.include_router(domain_learning_router)
api_v1_router.include_router(prediction_router)
api_v1_router.include_router(nlsa_router)
api_v1_router.include_router(voice_router)
api_v1_router.include_router(platform_auth_router)
api_v1_router.include_router(knowledge_domains_router)
api_v1_router.include_router(plugins_integrations_router)
api_v1_router.include_router(persona_bots_devices_router)
