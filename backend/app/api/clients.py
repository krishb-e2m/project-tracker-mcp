from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import AuthPrincipal, get_db, require_admin
from app.services import tracker_service
from app.services.tracker_service import (
    DuplicateEntityError,
    InvalidInputError,
    UnknownClientError,
)

router = APIRouter(tags=["clients"])


class ClientCreate(BaseModel):
    name: str


class ClientOut(BaseModel):
    id: int
    name: str
    created_at: datetime


class ClientDeleteOut(BaseModel):
    client_id: int
    projects: int
    tasks: int
    confirmation_required: bool
    deleted: bool


@router.post("/clients", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def post_client(
    body: ClientCreate,
    _: AuthPrincipal = Depends(require_admin),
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
    _: AuthPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[ClientOut]:
    """List all clients ordered alphabetically."""
    clients = tracker_service.list_clients(db)
    return [ClientOut(id=c.id, name=c.name, created_at=c.created_at) for c in clients]


@router.delete("/clients/{client_id}", response_model=ClientDeleteOut)
def delete_client(
    client_id: int,
    confirm: bool = Query(default=False),
    _: AuthPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ClientDeleteOut:
    """Delete a client after confirmation when it contains projects or tasks."""
    try:
        result = tracker_service.delete_client(db, client_id, confirm=confirm)
    except UnknownClientError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if result["confirmation_required"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={key: value for key, value in result.items() if key != "deleted"},
        )
    return ClientDeleteOut(**result)
