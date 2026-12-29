from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import AuthPrincipal, get_db, require_auth
from app.services import tracker_service
from app.services.tracker_service import DuplicateEntityError, InvalidInputError

router = APIRouter(tags=["clients"])


class ClientCreate(BaseModel):
    name: str


class ClientOut(BaseModel):
    id: int
    name: str
    created_at: datetime


@router.post("/clients", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def post_client(
    body: ClientCreate,
    _: AuthPrincipal = Depends(require_auth),
    db: Session = Depends(get_db),
) -> ClientOut:
    """Create a client."""
    try:
        client = tracker_service.create_client(db, body.name)
    except InvalidInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except DuplicateEntityError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return ClientOut(id=client.id, name=client.name, created_at=client.created_at)


@router.get("/clients", response_model=list[ClientOut])
def get_clients(
    _: AuthPrincipal = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[ClientOut]:
    """List all clients ordered alphabetically."""
    clients = tracker_service.list_clients(db)
    return [ClientOut(id=c.id, name=c.name, created_at=c.created_at) for c in clients]
