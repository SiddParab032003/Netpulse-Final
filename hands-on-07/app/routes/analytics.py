from fastapi import APIRouter, Depends

from app.db.database import get_session
from app.models import DeviceAnalytics
from app.repositories.analytics_repository import AnalyticsRepository
from app.services.analytics_service import AnalyticsService

router = APIRouter()


def get_analytics_service(session=Depends(get_session, scope="function")) -> AnalyticsService:
    return AnalyticsService(AnalyticsRepository(session))


@router.get("/analytics/devices", response_model=DeviceAnalytics)
def device_analytics(service: AnalyticsService = Depends(get_analytics_service)):
    return service.get_device_analytics()