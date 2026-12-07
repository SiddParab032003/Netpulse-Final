from app.models import DeviceAnalytics
from app.repositories.analytics_repository import AnalyticsRepository


class AnalyticsService:
    def __init__(self, repository: AnalyticsRepository) -> None:
        self.repository = repository

    def get_device_analytics(self) -> DeviceAnalytics:
        return self.repository.get_device_analytics()