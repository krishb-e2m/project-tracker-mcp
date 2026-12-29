from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Client, Project, Task, TeamMember

IST = ZoneInfo("Asia/Kolkata")


class UnknownEntityError(ValueError):
    """Raised when a client or owner name does not match any record."""


def get_today_ist() -> date:
    """Return today's date in the Asia/Kolkata timezone."""
    return datetime.now(IST).date()


def get_week_bounds(today: date) -> tuple[date, date]:
    """Return (Monday, Sunday) for the week containing today."""
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)
    return week_start, week_end


def _resolve_client(db: Session, client_name: str) -> Client:
    cleaned = client_name.strip()
    client = db.scalar(select(Client).where(func.lower(Client.name) == cleaned.lower()))
    if client is None:
        valid_names = db.scalars(select(Client.name).order_by(Client.name)).all()
        raise UnknownEntityError(
            f"Unknown client '{cleaned}'. Valid clients: {', '.join(valid_names)}"
        )
    return client


def _resolve_owner(db: Session, owner_name: str) -> TeamMember:
    cleaned = owner_name.strip()
    member = db.scalar(select(TeamMember).where(func.lower(TeamMember.name) == cleaned.lower()))
    if member is None:
        valid_names = db.scalars(select(TeamMember.name).order_by(TeamMember.name)).all()
        raise UnknownEntityError(
            f"Unknown owner '{cleaned}'. Valid owners: {', '.join(valid_names)}"
        )
    return member


def list_clients(db: Session) -> list[Client]:
    """Return all clients ordered alphabetically."""
    return list(db.scalars(select(Client).order_by(Client.name)).all())


def list_projects(db: Session, client_name: str | None = None) -> list[Project]:
    """Return projects ordered by client and name, optionally filtered by client name."""
    stmt = (
        select(Project)
        .join(Client, Project.client_id == Client.id)
        .options(joinedload(Project.client))
        .order_by(Client.name, Project.name)
    )
    if client_name is not None and client_name.strip():
        client = _resolve_client(db, client_name)
        stmt = stmt.where(Project.client_id == client.id)
    return list(db.scalars(stmt).all())


def list_tasks(
    db: Session,
    *,
    client_name: str | None = None,
    owner_name: str | None = None,
    status: str | None = None,
    due: str | None = None,
    search: str | None = None,
    limit: int = 50,
    today: date | None = None,
) -> dict:
    """Query tasks with filters, IST date rules, full counts per client, and truncation flag."""
    effective_today = today or get_today_ist()
    conditions = []

    if client_name is not None and client_name.strip():
        client = _resolve_client(db, client_name)
        conditions.append(Project.client_id == client.id)

    if owner_name is not None and owner_name.strip():
        owner = _resolve_owner(db, owner_name)
        conditions.append(Task.owner_id == owner.id)

    if status is not None:
        conditions.append(Task.status == status)

    if due == "overdue":
        conditions.append(Task.due_date < effective_today)
        conditions.append(Task.status != "done")
    elif due == "this_week":
        week_start, week_end = get_week_bounds(effective_today)
        conditions.append(Task.due_date >= week_start)
        conditions.append(Task.due_date <= week_end)
        conditions.append(Task.status != "done")

    if search is not None and search.strip():
        conditions.append(Task.title.ilike(f"%{search.strip()}%"))

    counts_stmt = (
        select(Client.name, func.count(Task.id))
        .select_from(Task)
        .join(Project, Task.project_id == Project.id)
        .join(Client, Project.client_id == Client.id)
        .where(*conditions)
        .group_by(Client.name)
        .order_by(Client.name)
    )
    counts_per_client = {name: count for name, count in db.execute(counts_stmt).all()}
    total = sum(counts_per_client.values())

    items_stmt = (
        select(Task)
        .join(Project, Task.project_id == Project.id)
        .join(Client, Project.client_id == Client.id)
        .options(
            joinedload(Task.project).joinedload(Project.client),
            joinedload(Task.owner),
        )
        .where(*conditions)
        .order_by(Task.due_date.asc(), Task.id.asc())
        .limit(limit)
    )
    tasks = list(db.scalars(items_stmt).all())

    items = [
        {
            "id": task.id,
            "title": task.title,
            "status": task.status,
            "due_date": task.due_date,
            "client": task.project.client.name,
            "project": task.project.name,
            "owner": task.owner.name if task.owner else None,
        }
        for task in tasks
    ]

    return {
        "items": items,
        "total": total,
        "counts_per_client": counts_per_client,
        "truncated": total > len(items),
        "today": effective_today,
    }
