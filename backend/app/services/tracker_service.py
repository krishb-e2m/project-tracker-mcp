from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models import Client, Project, Task, TeamMember

IST = ZoneInfo("Asia/Kolkata")
MAX_NAME_LENGTH = 200


class UnknownEntityError(ValueError):
    """Raised when a client or owner name does not match any record."""


class InvalidInputError(ValueError):
    """Raised when a create request contains an invalid field value."""


class UnknownProjectError(LookupError):
    """Raised when a project id does not match any record."""


class UnknownTaskError(LookupError):
    """Raised when a task id does not match any record."""


class UnknownClientError(LookupError):
    """Raised when a client id does not match any record."""


class ForbiddenTaskError(PermissionError):
    """Raised when a member attempts to update a task owned by someone else."""


class DuplicateEntityError(ValueError):
    """Raised when a create request violates a case-insensitive unique constraint."""


def get_today_ist() -> date:
    """Return today's date in the Asia/Kolkata timezone."""
    return datetime.now(IST).date()


def _clean_text(value: str, field: str, max_length: int = MAX_NAME_LENGTH) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise InvalidInputError(f"{field} cannot be blank")
    if len(cleaned) > max_length:
        raise InvalidInputError(f"{field} cannot exceed {max_length} characters")
    return cleaned


def _commit_creation(db: Session, constraint: str, message: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        diagnostic = getattr(exc.orig, "diag", None)
        if getattr(diagnostic, "constraint_name", None) == constraint:
            raise DuplicateEntityError(message) from exc
        raise


def create_client(db: Session, name: str) -> Client:
    """Create a client after normalizing and validating its name."""
    client = Client(name=_clean_text(name, "name"))
    db.add(client)
    _commit_creation(db, "uq_clients_name_lower", "A client with this name already exists")
    db.refresh(client)
    return client


def create_project(db: Session, client_name: str, name: str) -> Project:
    """Create a project for a named client."""
    cleaned_client_name = _clean_text(client_name, "client")
    client = _resolve_client(db, cleaned_client_name)
    project = Project(client_id=client.id, name=_clean_text(name, "name"))
    db.add(project)
    _commit_creation(
        db,
        "uq_projects_client_name_lower",
        "A project with this name already exists for this client",
    )
    db.refresh(project)
    return project


def create_task(
    db: Session,
    project_id: int,
    title: str,
    due_date: date,
    owner_name: str | None = None,
    status: str = "todo",
) -> Task:
    """Create a task, resolving its project and optional owner by name."""
    if status not in {"todo", "in_progress", "done"}:
        raise InvalidInputError("status must be todo, in_progress, or done")

    project = db.scalar(
        select(Project).where(Project.id == project_id).options(joinedload(Project.client))
    )
    if project is None:
        raise UnknownProjectError(f"Unknown project_id '{project_id}'")

    owner_id = None
    if owner_name is not None:
        owner = _resolve_owner(db, _clean_text(owner_name, "owner"), active_only=True)
        owner_id = owner.id

    task = Task(
        project_id=project.id,
        owner_id=owner_id,
        title=_clean_text(title, "title"),
        status=status,
        due_date=due_date,
    )
    db.add(task)
    _commit_creation(
        db,
        "uq_tasks_project_title_lower",
        "A task with this title already exists in this project",
    )
    db.refresh(task)
    return task


def update_task_status(
    db: Session, task_id: int, status: str, member_id: int | None = None
) -> dict:
    """Update a task's status and return its previous and current values."""
    if status not in {"todo", "in_progress", "done"}:
        raise InvalidInputError("status must be todo, in_progress, or done")

    task = db.get(Task, task_id)
    if task is None:
        raise UnknownTaskError(f"Unknown task_id '{task_id}'")
    if member_id is not None and task.owner_id != member_id:
        raise ForbiddenTaskError("Members can update the status of their own tasks only")

    old_status = task.status
    task.status = status
    db.commit()
    db.refresh(task)
    return {
        "task_id": task.id,
        "old_status": old_status,
        "new_status": task.status,
    }


def update_task_due_date(db: Session, task_id: int, due_date: date) -> dict:
    """Update a task's due date and return its previous and current values."""
    task = db.get(Task, task_id)
    if task is None:
        raise UnknownTaskError(f"Unknown task_id '{task_id}'")

    old_due_date = task.due_date
    task.due_date = due_date
    db.commit()
    db.refresh(task)
    return {
        "task_id": task.id,
        "old_due_date": old_due_date,
        "new_due_date": task.due_date,
    }


def update_task_owner(db: Session, task_id: int, owner_id: int | None) -> dict:
    """Assign an active team member, or unassign a task."""
    task = db.get(Task, task_id)
    if task is None:
        raise UnknownTaskError(f"Unknown task_id '{task_id}'")

    owner = (
        db.scalar(select(TeamMember).where(TeamMember.id == owner_id).with_for_update())
        if owner_id is not None
        else None
    )
    if owner_id is not None and (owner is None or not owner.is_active):
        raise UnknownEntityError(f"Unknown or inactive owner_id '{owner_id}'")

    old_owner_id = task.owner_id
    task.owner_id = owner.id if owner else None
    db.commit()
    return {
        "task_id": task.id,
        "old_owner_id": old_owner_id,
        "new_owner_id": task.owner_id,
    }


def delete_task(db: Session, task_id: int, confirm: bool = False) -> dict:
    """Preview or delete a task in one database transaction."""
    task = db.scalar(
        select(Task)
        .where(Task.id == task_id)
        .options(joinedload(Task.project).joinedload(Project.client))
    )
    if task is None:
        raise UnknownTaskError(f"Unknown task_id '{task_id}'")

    result = {
        "task_id": task.id,
        "title": task.title,
        "client": task.project.client.name,
        "project": task.project.name,
        "confirmation_required": not confirm,
        "deleted": False,
    }
    if not confirm:
        return result

    db.delete(task)
    db.commit()
    result["confirmation_required"] = False
    result["deleted"] = True
    return result


def delete_project(db: Session, project_id: int, confirm: bool = False) -> dict:
    """Preview or delete a project and its tasks after explicit confirmation."""
    project = db.scalar(select(Project).where(Project.id == project_id).with_for_update())
    if project is None:
        raise UnknownProjectError(f"Unknown project_id '{project_id}'")

    task_count = db.scalar(select(func.count(Task.id)).where(Task.project_id == project_id)) or 0
    result = {
        "project_id": project_id,
        "name": project.name,
        "client": project.client.name,
        "tasks": task_count,
        "confirmation_required": not confirm,
        "deleted": False,
    }
    if not confirm:
        return result

    db.delete(project)
    db.commit()
    result["confirmation_required"] = False
    result["deleted"] = True
    return result


def delete_client(db: Session, client_id: int, confirm: bool = False) -> dict:
    """Preview or delete a client and its projects and tasks after confirmation."""
    client = db.scalar(select(Client).where(Client.id == client_id).with_for_update())
    if client is None:
        raise UnknownClientError(f"Unknown client_id '{client_id}'")

    db.scalars(
        select(Project.id)
        .where(Project.client_id == client_id)
        .with_for_update()
    ).all()
    project_count = (
        db.scalar(select(func.count(Project.id)).where(Project.client_id == client_id)) or 0
    )
    task_count = (
        db.scalar(
            select(func.count(Task.id))
            .join(Project, Task.project_id == Project.id)
            .where(Project.client_id == client_id)
        )
        or 0
    )
    result = {
        "client_id": client_id,
        "name": client.name,
        "projects": project_count,
        "tasks": task_count,
        "confirmation_required": not confirm,
        "deleted": False,
    }
    if not confirm:
        return result

    db.delete(client)
    db.commit()
    result["confirmation_required"] = False
    result["deleted"] = True
    return result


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


def _resolve_owner(db: Session, owner_name: str, active_only: bool = False) -> TeamMember:
    cleaned = owner_name.strip()
    conditions = [func.lower(TeamMember.name) == cleaned.lower()]
    if active_only:
        conditions.append(TeamMember.is_active.is_(True))
    owner_stmt = select(TeamMember).where(*conditions)
    if active_only:
        owner_stmt = owner_stmt.with_for_update()
    member = db.scalar(owner_stmt)
    if member is None:
        valid_stmt = select(TeamMember.name).order_by(TeamMember.name)
        if active_only:
            valid_stmt = valid_stmt.where(TeamMember.is_active.is_(True))
        valid_names = db.scalars(valid_stmt).all()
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
    member_id: int | None = None,
) -> dict:
    """Query tasks with filters, IST date rules, full counts per client, and truncation flag."""
    effective_today = today or get_today_ist()
    conditions = []
    if member_id is not None:
        conditions.append(Task.owner_id == member_id)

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
    elif due in {"this_week", "calendar_week"}:
        week_start, week_end = get_week_bounds(effective_today)
        conditions.append(Task.due_date >= week_start)
        conditions.append(Task.due_date <= week_end)
        if due == "this_week":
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
