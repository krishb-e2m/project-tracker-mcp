from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def health_check() -> dict[str, str]:
    """Liveness check for local Docker and Railway deployment."""
    return {"status": "ok", "service": "project-tracker-api"}
