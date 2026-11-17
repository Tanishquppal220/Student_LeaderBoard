from pathlib import Path

# Application root directory (/app/app or backend/app)
root: Path = Path(__file__).resolve().parent
ROOT_DIR: Path = root

__all__ = ["root", "ROOT_DIR"]
