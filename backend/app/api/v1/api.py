from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router
from app.api.v1.badges import router as badges_router
from app.api.v1.export import router as export_router
from app.api.v1.leaderboard import router as leaderboard_router
from app.api.v1.platforms import router as platforms_router
from app.api.v1.scoring import router as scoring_router
from app.api.v1.students import router as students_router
from app.api.v1.uploads import router as uploads_router
from app.api.v1.websockets import router as websockets_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(students_router)
api_router.include_router(uploads_router)
api_router.include_router(platforms_router)
api_router.include_router(scoring_router)
api_router.include_router(leaderboard_router)
api_router.include_router(admin_router)
api_router.include_router(websockets_router)
api_router.include_router(badges_router)
api_router.include_router(analytics_router)
api_router.include_router(export_router)
