from datetime import timezone

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import DeviceAlertCount, DeviceAnalytics, DeviceTypeAnalytics, LatestDeviceAlert


class AnalyticsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_device_analytics(self) -> DeviceAnalytics:
        totals = self.session.execute(select(
            func.count(DeviceRow.device_id),
            func.coalesce(func.sum(case((DeviceRow.status == "online", 1), else_=0)), 0),
            func.coalesce(func.sum(case((DeviceRow.status == "offline", 1), else_=0)), 0),
        )).one()

        grouped = self.session.execute(
            select(DeviceRow.device_type, DeviceRow.status, func.count(DeviceRow.device_id))
            .where(or_(DeviceRow.status == "online", DeviceRow.status == "offline"))
            .group_by(DeviceRow.device_type, DeviceRow.status)
        ).all()
        counts = {(device_type, status): count for device_type, status, count in grouped}
        device_types = [
            DeviceTypeAnalytics(
                device_type=device_type,
                total_devices=counts.get((device_type, "online"), 0) + counts.get((device_type, "offline"), 0),
                online_count=counts.get((device_type, "online"), 0),
                offline_count=counts.get((device_type, "offline"), 0),
            )
            for device_type in ("router", "switch", "server")
        ]

        alert_count = func.count(AlertRow.id)
        grouped_alerts = (
            select(DeviceRow.device_id, DeviceRow.name, alert_count.label("alert_count"))
            .outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
        )
        alerts_by_device = [DeviceAlertCount(**row._mapping) for row in self.session.execute(
            grouped_alerts.order_by(DeviceRow.device_id)
        )]
        repeated = [DeviceAlertCount(**row._mapping) for row in self.session.execute(
            grouped_alerts.having(alert_count > 1).order_by(alert_count.desc(), DeviceRow.device_id)
        )]

        ranked_alerts = select(
            AlertRow.id, AlertRow.device_id, AlertRow.message, AlertRow.timestamp,
            func.row_number().over(
                partition_by=AlertRow.device_id,
                order_by=(AlertRow.timestamp.desc(), AlertRow.id.desc()),
            ).label("position"),
        ).subquery()
        latest_rows = self.session.execute(
            select(DeviceRow.device_id, DeviceRow.name, ranked_alerts.c.message, ranked_alerts.c.timestamp)
            .join(ranked_alerts, and_(ranked_alerts.c.device_id == DeviceRow.device_id, ranked_alerts.c.position == 1))
            .order_by(ranked_alerts.c.timestamp.desc(), ranked_alerts.c.id.desc())
            .limit(10)
        ).all()
        latest = [
            LatestDeviceAlert(
                device_id=row.device_id, name=row.name, message=row.message,
                timestamp=row.timestamp.replace(tzinfo=timezone.utc) if row.timestamp.tzinfo is None else row.timestamp,
            )
            for row in latest_rows
        ]

        return DeviceAnalytics(
            total_devices=totals[0], online_count=totals[1], offline_count=totals[2],
            device_types=device_types,
            total_alerts=self.session.scalar(select(func.count(AlertRow.id))),
            alerts_by_device=alerts_by_device,
            repeated_alert_device_count=len(repeated), repeated_alert_devices=repeated,
            latest_alerts=latest,
        )