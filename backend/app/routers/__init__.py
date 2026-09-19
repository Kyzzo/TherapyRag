from fastapi import HTTPException


def not_implemented() -> None:
    """Placeholder body for endpoints that are contracted but not built yet."""
    raise HTTPException(status_code=501, detail="Not implemented yet")
