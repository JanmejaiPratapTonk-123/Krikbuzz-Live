from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/api/health")
async def health_check() -> dict[str, str]:
    """Liveness health check required by evaluation and load balancers."""
    return {"status": "ok"}
