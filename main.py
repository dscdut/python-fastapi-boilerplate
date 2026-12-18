import uvicorn

from src.app import create_app
from src.core.config import settings

if __name__ == "__main__":
    uvicorn.run(
        "src.app:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        reload=settings.reload,
        reload_dirs=["src"] if settings.reload else None,
    )
else:
    app = create_app()
