from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, false, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models import Client, Project, Task, Team, TeamMember

IST = ZoneInfo("Asia/Kolkata")
MAX_NAME_LENGTH = 200
VALID_STATUSES = ("todo", "in_progress", "qa", "done")
ROLE_RANK = {
    "ai_intern": 1,
    "associate_ai_engineer": 2,
    "ai_engineer": 3,
    "admin": 4,
}
JUNIOR_ROLES_BY_ROLE: dict[str, tuple[str, ...]] = {
    "ai_engineer": ("associate_ai_engineer", "ai_intern"),
    "associate_ai_engineer": ("ai_intern",),
}


class UnknownEntityError(ValueError):
    """Raised when a client, owner, or team name does not match any record."""


class InvalidInputError(ValueError):
    """Raised when a create or update request contains an invalid field value."""


class UnknownProjectError(LookupError):
    """Raised when a project id does not match any record."""


class UnknownTaskError(LookupError):
    """Raised when a task id does not match any record."""


class UnknownClientError(LookupError):
    """Raised when a client id does not match any record."""


class ForbiddenTaskError(PermissionError):
    """Raised when a user lacks permission to update a task."""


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


def get_allowed_statuses(
    task: Task,
    *,
    actor_role: str = "admin",
    actor_member_id: int | None = None,
    actor_team_id: int | None = None,
) -> list[str]:
    """Return the task statuses the given user is allowed to choose for this task."""
    if actor_role == "admin":
        return list(VALID_STATUSES)

    if task.owner_id is None:
        return []

    if task.owner_id == actor_member_id:
        if actor_role == "ai_engineer":
            return list(VALID_STATUSES)
        if actor_role in {"associate_ai_engineer", "ai_intern"}:
            if task.status == "done":
                return []
            return ["todo", "in_progress", "qa"]
        return []

    owner = task.owner
    if (
        owner is not None
        and actor_team_id is not None
        and owner.team_id == actor_team_id
        and ROLE_RANK.get(actor_role, 0) > ROLE_RANK.get(owner.role, 0)
        and task.status == "qa"
    ):
        return ["in_progress", "done"]

    return []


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
    if status not in VALID_STATUSES:
        raise InvalidInputError("status must be todo, in_progress, qa, or done")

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
    db: Session,
    task_id: int,
    status: str,
    *,
    actor_role: str = "admin",
    actor_member_id: int | None = None,
    actor_team_id: int | None = None,
) -> dict:
    """Update a task's status following role, team, and QA review rules."""
    if status not in VALID_STATUSES:
        raise InvalidInputError("status must be todo, in_progress, qa, or done")

    task = db.scalar(
        select(Task).where(Task.id == task_id).options(joinedload(Task.owner))
    )
    if task is None:
        raise UnknownTaskError(f"Unknown task_id '{task_id}'")

    old_status = task.status
    new_status = status
    redirected_to_qa = False
    message: str | None = None

    if actor_role == "admin":
        pass
    elif task.owner_id is None:
        raise ForbiddenTaskError("Unassigned tasks can only be updated by an admin")
    elif task.owner_id == actor_member_id:
        if actor_role == "ai_engineer":
            pass
        elif actor_role in {"associate_ai_engineer", "ai_intern"}:
            if task.status == "done":
                if status != "done":
                    raise ForbiddenTaskError("Cannot reopen a completed task")
            elif status == "done":
                new_status = "qa"
                redirected_to_qa = True
                message = (
                    "Sent to QA instead of done; a higher role in your team must approve it."
                )
        else:
            raise ForbiddenTaskError("You do not have permission to update this task")
    else:
        owner = task.owner
        is_senior_same_team = (
            owner is not None
            and actor_team_id is not None
            and owner.team_id == actor_team_id
            and ROLE_RANK.get(actor_role, 0) > ROLE_RANK.get(owner.role, 0)
        )
        if not is_senior_same_team:
            raise ForbiddenTaskError("You do not have permission to update this task")
        if task.status != "qa":
            raise ForbiddenTaskError(
                "You can only approve or send back a junior's task when it is in QA"
            )
        if status not in {"in_progress", "done"}:
            raise ForbiddenTaskError(
                "Junior tasks in QA can only be approved (done) or sent back (in_progress)"
            )

    task.status = new_status
    db.commit()
    db.refresh(task)
    return {
        "task_id": task.id,
        "old_status": old_status,
        "new_status": task.status,
        "redirected_to_qa": redirected_to_qa,
        "message": message,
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
    """Assign an active team member or unassign a task; reassigning a QA task resets it."""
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
    new_owner_id = owner.id if owner else None
    old_status = task.status

    task.owner_id = new_owner_id
    if task.status == "qa" and new_owner_id != old_owner_id:
        task.status = "in_progress"

    db.commit()
    db.refresh(task)
    return {
        "task_id": task.id,
        "old_owner_id": old_owner_id,
        "new_owner_id": task.owner_id,
        "old_status": old_status,
        "new_status": task.status,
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
        select(Project.id).where(Project.client_id == client_id).with_for_update()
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


def _resolve_team(db: Session, team_name: str) -> Team:
    cleaned = team_name.strip()
    team = db.scalar(select(Team).where(func.lower(Team.name) == cleaned.lower()))
    if team is None:
        valid_names = db.scalars(select(Team.name).order_by(Team.name)).all()
        raise UnknownEntityError(
            f"Unknown team '{cleaned}'. Valid teams: {', '.join(valid_names)}"
        )
    return team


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


def _visibility_condition(actor_role: str, actor_member_id: int | None, actor_team_id: int | None):
    if actor_role == "admin":
        return None
    if actor_role == "ai_intern":
        return Task.owner_id == actor_member_id
    junior_roles = JUNIOR_ROLES_BY_ROLE.get(actor_role)
    if junior_roles and actor_team_id is not None:
        return or_(
            Task.owner_id == actor_member_id,
            and_(
                TeamMember.team_id == actor_team_id,
                TeamMember.role.in_(junior_roles),
            ),
        )
    return false()


def _pending_review_condition(actor_role: str, actor_team_id: int | None):
    if actor_role == "admin":
        return Task.status == "qa"
    junior_roles = JUNIOR_ROLES_BY_ROLE.get(actor_role)
    if junior_roles and actor_team_id is not None:
        return and_(
            Task.status == "qa",
            TeamMember.team_id == actor_team_id,
            TeamMember.role.in_(junior_roles),
        )
    return false()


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
    team_name: str | None = None,
    status: str | None = None,
    due: str | None = None,
    search: str | None = None,
    pending_review: bool = False,
    limit: int = 50,
    today: date | None = None,
    actor_role: str = "admin",
    actor_member_id: int | None = None,
    actor_team_id: int | None = None,
) -> dict:
    """Query tasks with visibility, team, QA review, IST date rules, and full counts."""
    effective_today = today or get_today_ist()
    conditions = []

    vis_cond = _visibility_condition(actor_role, actor_member_id, actor_team_id)
    if vis_cond is not None:
        conditions.append(vis_cond)

    if pending_review:
        conditions.append(_pending_review_condition(actor_role, actor_team_id))

    if client_name is not None and client_name.strip():
        client = _resolve_client(db, client_name)
        conditions.append(Project.client_id == client.id)

    if owner_name is not None and owner_name.strip():
        owner = _resolve_owner(db, owner_name)
        conditions.append(Task.owner_id == owner.id)

    if team_name is not None and team_name.strip():
        team = _resolve_team(db, team_name)
        conditions.append(TeamMember.team_id == team.id)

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
        .outerjoin(TeamMember, Task.owner_id == TeamMember.id)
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
        .outerjoin(TeamMember, Task.owner_id == TeamMember.id)
        .options(
            joinedload(Task.project).joinedload(Project.client),
            joinedload(Task.owner).joinedload(TeamMember.team),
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
            "team": task.owner.team.name if task.owner and task.owner.team else None,
            "allowed_statuses": get_allowed_statuses(
                task,
                actor_role=actor_role,
                actor_member_id=actor_member_id,
                actor_team_id=actor_team_id,
            ),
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
