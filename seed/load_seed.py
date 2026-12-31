from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import bcrypt
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import Client, Project, Task, Team, TeamMember
from app.services.auth_service import hash_password

IST = ZoneInfo("Asia/Kolkata")

TEAMS = ["Team Alpha", "Team Beta"]

# Tuple format: (name, email, role, team_name)
TEAM_MEMBERS = [
    ("Aarav Mehta", "aarav@e2m.example", "ai_engineer", "Team Alpha"),
    ("Priya Nair", "priya@e2m.example", "associate_ai_engineer", "Team Alpha"),
    ("Rohan Kapoor", "rohan@e2m.example", "ai_intern", "Team Alpha"),
    ("Sneha Joshi", "sneha@e2m.example", "ai_engineer", "Team Beta"),
    ("Vikram Rao", "vikram@e2m.example", "associate_ai_engineer", "Team Beta"),
    ("Meera Patel", "meera@e2m.example", "ai_intern", "Team Beta"),
]
ADMIN_MEMBER = ("Project Admin", "admin@e2m.example")

CLIENTS_AND_PROJECTS: dict[str, list[str]] = {
    "Brightside Studio": ["Website Redesign", "SEO Audit Q1", "Brand Kit Refresh"],
    "Northwind Logistics": ["Fleet Portal", "Driver Onboarding App", "API Integration"],
    "Harbor Health": ["Patient Intake Form", "Appointment Reminders"],
    "Cedar & Co": ["E-commerce Checkout", "Holiday Email Campaign"],
    "PixelForge Games": ["Community Forum", "Launch Trailer Site"],
}

# 60 tasks: 5 per project across 12 projects.
# Tuple format: (title, owner_email_or_none, status, day_offset_from_today)
# Counts: 15 overdue (day_offset < 0 and status != "done"), 8 unassigned (owner is None).
SEED_TASKS_BY_PROJECT: dict[tuple[str, str], list[tuple[str, str | None, str, int]]] = {
    ("Brightside Studio", "Website Redesign"): [
        ("Update homepage hero and pricing", "aarav@e2m.example", "in_progress", -3),
        ("Compress hero and portfolio images", "priya@e2m.example", "todo", -2),
        ("Review mobile nav drawer spacing", "rohan@e2m.example", "done", -4),
        ("Connect contact form to CRM", None, "todo", 2),
        ("Publish staging preview for client", "aarav@e2m.example", "todo", 5),
    ],
    ("Brightside Studio", "SEO Audit Q1"): [
        ("Fix duplicate meta descriptions", "priya@e2m.example", "todo", -5),
        ("Submit updated XML sitemap", "sneha@e2m.example", "done", -1),
        ("Audit core web vitals report", "priya@e2m.example", "in_progress", 1),
        ("Add structured data to case studies", None, "todo", 4),
        ("Share keyword gap deck", "vikram@e2m.example", "todo", 9),
    ],
    ("Brightside Studio", "Brand Kit Refresh"): [
        ("Finalize secondary color tokens", "sneha@e2m.example", "in_progress", -1),
        ("Export SVG icon pack", "rohan@e2m.example", "done", -6),
        ("Draft typography usage guide", "sneha@e2m.example", "todo", 0),
        ("Update social media templates", "aarav@e2m.example", "todo", 3),
        ("Archive legacy logo files", None, "todo", 8),
    ],
    ("Northwind Logistics", "Fleet Portal"): [
        ("Fix live GPS map marker lag", "rohan@e2m.example", "in_progress", -4),
        ("Add CSV export for trip logs", "vikram@e2m.example", "todo", -2),
        ("Patch dispatch filter pagination", "rohan@e2m.example", "done", -3),
        ("Verify role permissions on reports", "priya@e2m.example", "todo", 1),
        ("Write release notes for v2.4", None, "todo", 6),
    ],
    ("Northwind Logistics", "Driver Onboarding App"): [
        ("Test license upload on Android", "vikram@e2m.example", "todo", -6),
        ("Translate welcome screens to Hindi", "sneha@e2m.example", "done", -2),
        ("Add OTP retry countdown timer", "vikram@e2m.example", "in_progress", 0),
        ("Review background check webhook", "aarav@e2m.example", "todo", 4),
        ("Prepare App Store screenshots", "priya@e2m.example", "todo", 10),
    ],
    ("Northwind Logistics", "API Integration"): [
        ("Rotate sandbox webhook secret", "rohan@e2m.example", "todo", -3),
        ("Document rate limit headers", "aarav@e2m.example", "done", -5),
        ("Handle carrier timeout retries", "rohan@e2m.example", "in_progress", 2),
        ("Run load test on tracking endpoint", None, "todo", 5),
        ("Sign off production cutover checklist", "vikram@e2m.example", "todo", 11),
    ],
    ("Harbor Health", "Patient Intake Form"): [
        ("Validate insurance ID format", "priya@e2m.example", "in_progress", -2),
        ("Add keyboard focus states", "sneha@e2m.example", "done", -4),
        ("Test PDF summary generation", "priya@e2m.example", "todo", 1),
        ("Review consent copy with compliance", "aarav@e2m.example", "todo", 3),
        ("Clean up unused form drafts", None, "todo", 7),
    ],
    ("Harbor Health", "Appointment Reminders"): [
        ("Fix timezone offset in SMS template", "vikram@e2m.example", "todo", -5),
        ("Verify opt-out link tracking", "rohan@e2m.example", "done", -1),
        ("Add 24-hour reminder toggle", "vikram@e2m.example", "in_progress", 2),
        ("Test bounce alert notifications", "sneha@e2m.example", "todo", 6),
        ("Schedule clinic pilot review", "aarav@e2m.example", "todo", 12),
    ],
    ("Cedar & Co", "E-commerce Checkout"): [
        ("Resolve Apple Pay button alignment", "sneha@e2m.example", "in_progress", -1),
        ("Update shipping tax table", "aarav@e2m.example", "done", -7),
        ("Add promo code error message", "sneha@e2m.example", "todo", 0),
        ("Test guest checkout flow", None, "todo", 3),
        ("Monitor conversion funnel metrics", "priya@e2m.example", "todo", 9),
    ],
    ("Cedar & Co", "Holiday Email Campaign"): [
        ("Approve final hero banner copy", "aarav@e2m.example", "todo", -4),
        ("Segment VIP repeat buyers list", "priya@e2m.example", "done", -3),
        ("QA dark mode email rendering", "sneha@e2m.example", "in_progress", 1),
        ("Set UTM tags on CTA links", "aarav@e2m.example", "todo", 4),
        ("Schedule A/B subject line send", "rohan@e2m.example", "todo", 8),
    ],
    ("PixelForge Games", "Community Forum"): [
        ("Tune spam filter threshold", "rohan@e2m.example", "todo", -3),
        ("Enable markdown code blocks", "vikram@e2m.example", "done", -2),
        ("Pin patch notes thread", "rohan@e2m.example", "todo", 2),
        ("Test Discord SSO callback", "vikram@e2m.example", "in_progress", 5),
        ("Review moderator escalation guide", None, "todo", 10),
    ],
    ("PixelForge Games", "Launch Trailer Site"): [
        ("Optimize 4K video poster load", "vikram@e2m.example", "in_progress", -2),
        ("Add Steam wishlist CTA tracking", "aarav@e2m.example", "done", -5),
        ("Check press kit zip download", "priya@e2m.example", "todo", -1),
        ("Update release countdown timer", "vikram@e2m.example", "todo", 4),
        ("Run final Lighthouse audit", "sneha@e2m.example", "todo", 7),
    ],
}


def seed_data(
    db: Session,
    demo_password: str | None = None,
    admin_password: str | None = None,
) -> dict[str, int]:
    """Load sample teams, team members, clients, projects, and tasks idempotently."""
    settings = get_settings()
    password = demo_password or settings.seed_demo_password
    admin_password = admin_password or settings.seed_admin_password
    today = datetime.now(IST).date()

    teams_by_name: dict[str, Team] = {}
    for team_name in TEAMS:
        team = db.scalar(select(Team).where(func.lower(Team.name) == team_name.lower()))
        if team is None:
            team = Team(name=team_name)
            db.add(team)
            db.flush()
        teams_by_name[team_name] = team

    members_by_email: dict[str, TeamMember] = {}
    for name, email, role, team_name in TEAM_MEMBERS:
        existing = db.scalar(
            select(TeamMember).where(func.lower(TeamMember.email) == email.lower())
        )
        if existing is None:
            existing = TeamMember(
                name=name,
                email=email,
                password_hash=hash_password(password),
                role=role,
                team_id=teams_by_name[team_name].id,
            )
            db.add(existing)
            db.flush()
        elif not bcrypt.checkpw(password.encode("utf-8"), existing.password_hash.encode("utf-8")):
            existing.password_hash = hash_password(password)
            db.flush()
        members_by_email[email.lower()] = existing

    admin_name, admin_email = ADMIN_MEMBER
    admin = db.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == admin_email.lower())
    )
    if admin is None:
        admin = TeamMember(
            name=admin_name,
            email=admin_email,
            password_hash=hash_password(admin_password),
            role="admin",
            team_id=None,
        )
        db.add(admin)
        db.flush()
    elif not bcrypt.checkpw(admin_password.encode("utf-8"), admin.password_hash.encode("utf-8")):
        admin.password_hash = hash_password(admin_password)
        db.flush()

    if db.scalar(select(func.count(Client.id))) == 0:
        projects_by_key: dict[tuple[str, str], Project] = {}
        for client_name, project_names in CLIENTS_AND_PROJECTS.items():
            client = Client(name=client_name)
            db.add(client)
            db.flush()

            for project_name in project_names:
                project = Project(client_id=client.id, name=project_name)
                db.add(project)
                db.flush()
                projects_by_key[(client_name.lower(), project_name.lower())] = project

        for (client_name, project_name), tasks in SEED_TASKS_BY_PROJECT.items():
            project = projects_by_key[(client_name.lower(), project_name.lower())]
            for title, owner_email, status, day_offset in tasks:
                owner_id = members_by_email[owner_email.lower()].id if owner_email else None
                db.add(
                    Task(
                        project_id=project.id,
                        owner_id=owner_id,
                        title=title,
                        status=status,
                        due_date=today + timedelta(days=day_offset),
                    )
                )

    db.commit()

    return {
        "teams": db.scalar(select(func.count(Team.id))) or 0,
        "team_members": db.scalar(select(func.count(TeamMember.id))) or 0,
        "clients": db.scalar(select(func.count(Client.id))) or 0,
        "projects": db.scalar(select(func.count(Project.id))) or 0,
        "tasks": db.scalar(select(func.count(Task.id))) or 0,
    }


def main() -> None:
    with SessionLocal() as db:
        counts = seed_data(db)
        print(
            "Seed complete: "
            f"{counts['teams']} teams, "
            f"{counts['team_members']} team_members, "
            f"{counts['clients']} clients, "
            f"{counts['projects']} projects, "
            f"{counts['tasks']} tasks"
        )


if __name__ == "__main__":
    main()
