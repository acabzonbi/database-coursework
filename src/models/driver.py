from sqlalchemy import String, Float, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Driver(Base):
    __tablename__ = "drivers"

    driver_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    license_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)

    cars: Mapped[list["Car"]] = relationship(
        "Car", back_populates="driver", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        CheckConstraint("rating >= 0 AND rating <= 5", name="ck_driver_rating"),
    )
