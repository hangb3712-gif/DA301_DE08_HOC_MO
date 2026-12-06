"""Root FastAPI entrypoint alias for Vercel."""
from api.index import app

__all__ = ["app"]
