from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Float, Date, DateTime,
    Boolean, ForeignKey, Text
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    target_lat = Column(Float, nullable=False)
    target_lon = Column(Float, nullable=False)
    visit_days = Column(String(100), nullable=False)  # "5,10,20"
    registration_date = Column(Date, nullable=False, default=date.today)
    state = Column(String(30), nullable=False, default="registered")

    # notification times
    prelim_notify_time = Column(String(5), nullable=True)   # "HH:MM"
    current_notify_time = Column(String(5), nullable=True)  # "HH:MM"

    # stats
    visits_done = Column(Integer, default=0, nullable=False)
    visits_missed = Column(Integer, default=0, nullable=False)

    visits = relationship("Visit", back_populates="user", cascade="all, delete-orphan")
    holidays = relationship("UserHoliday", back_populates="user", cascade="all, delete-orphan")


class Visit(Base):
    __tablename__ = "visits"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    scheduled_date = Column(Date, nullable=False)
    status = Column(String(20), nullable=False, default="pending")
    # pending / success / missed
    completed_at = Column(DateTime, nullable=True)
    distance_m = Column(Float, nullable=True)

    # notification state
    prelim_sent = Column(Boolean, default=False)
    current_notify_started = Column(Boolean, default=False)
    last_hourly_sent = Column(DateTime, nullable=True)
    day_ended = Column(Boolean, default=False)

    user = relationship("User", back_populates="visits")


class UserHoliday(Base):
    __tablename__ = "user_holidays"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    holiday_date = Column(Date, nullable=False)

    user = relationship("User", back_populates="holidays")


class GlobalHoliday(Base):
    __tablename__ = "global_holidays"

    id = Column(Integer, primary_key=True)
    holiday_date = Column(Date, unique=True, nullable=False)


class BotSettings(Base):
    __tablename__ = "bot_settings"

    id = Column(Integer, primary_key=True)
    key = Column(String(50), unique=True, nullable=False)
    value = Column(Text, nullable=False)
