from sqlalchemy import String, ForeignKey, CheckConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Car(Base):
    __tablename__ = "cars"

    car_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.driver_id", ondelete="CASCADE"), nullable=False)
    brand: Mapped[str] = mapped_column(String(50), nullable=False)
    model: Mapped[str] = mapped_column(String(50), nullable=False)
    plate_number: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    color: Mapped[str] = mapped_column(String(30), nullable=False)

    driver: Mapped["Driver"] = relationship("Driver", back_populates="cars")
    orders: Mapped[list["Order"]] = relationship("Order", back_populates="car")

    __table_args__ = (
        CheckConstraint("length(plate_number) >= 5", name="ck_plate_length"),
        Index("idx_cars_driver_id", "driver_id"),
    )
