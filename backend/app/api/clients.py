from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import AuthPrincipal, get_db, require_auth
from app.services import tracker_service

router = APIRouter(tags=["clients"])


class ClientOut(BaseModel):
    id: int
    name: str
    created_at: datetime


@router.get("/clients", response_model=list[ClientOut])
def get_clients(
    _: AuthPrincipal = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[ClientOut]:
    """List all clients ordered alphabetically."""
    clients = tracker_service.list_clients(db)
    return [ClientOut(id=c.id, name=c.name, created_at=c.created_at) for c in clients]
