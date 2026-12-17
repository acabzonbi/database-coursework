from sqlalchemy.orm import Session

from src.models import Client


class ClientRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, client_id: int) -> Client | None:
        return self.session.get(Client, client_id)
