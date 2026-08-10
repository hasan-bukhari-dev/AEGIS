from __future__ import annotations
import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from aegis_api.db.base import Base

def utcnow(): return datetime.now(timezone.utc)

class AppPreference(Base):
    __tablename__='app_preferences'
    key: Mapped[str]=mapped_column(String(120),primary_key=True)
    value: Mapped[str]=mapped_column(Text,nullable=False)
    updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow,nullable=False)

class NotificationDelivery(Base):
    __tablename__='notification_deliveries'
    delivery_id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid.uuid4()))
    dedup_key: Mapped[str]=mapped_column(String(240),nullable=False,unique=True)
    notification_type: Mapped[str]=mapped_column(String(64),nullable=False,index=True)
    title: Mapped[str]=mapped_column(String(240),nullable=False)
    body: Mapped[str]=mapped_column(Text,nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow,nullable=False)
    delivered_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
