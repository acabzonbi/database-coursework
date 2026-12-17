from sqlalchemy.orm import Session

from src.models import Car


class CarRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, car_id: int) -> Car | None:
        return self.session.get(Car, car_id)
