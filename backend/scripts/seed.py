import asyncio
import logging
import sys
from pathlib import Path

# Add backend directory to sys.path so app imports work when run as a standalone script
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.core.init_db import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

logger = logging.getLogger(__name__)


def main() -> None:
    logger.info("Initializing database with demo credentials...")
    try:
        asyncio.run(init_db())
        logger.info("Demo credentials successfully verified and initialized.")
    except Exception as exc:
        logger.error("Failed to seed database: %s", exc, exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
