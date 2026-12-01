import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from app.core.config import settings

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MANAGED_HANDLER_ATTR = "_student_leaderboard_managed_handler"
TARGET_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi", "app")


def _is_managed_handler(handler: logging.Handler) -> bool:
    return bool(getattr(handler, MANAGED_HANDLER_ATTR, False))


def _is_pytest_handler(handler: logging.Handler) -> bool:
    return "pytest" in type(handler).__module__


def _remove_managed_handlers(logger: logging.Logger) -> None:
    """Remove and close handlers previously attached by setup_logging()."""
    kept: list[logging.Handler] = []
    for handler in list(logger.handlers):
        if _is_managed_handler(handler):
            try:
                handler.flush()
                handler.close()
            except Exception:
                pass
        else:
            kept.append(handler)
    logger.handlers = kept


def _configure_child_logger(logger_name: str, level: int) -> None:
    """Ensure framework and app loggers propagate cleanly to root without duplicates."""
    child = logging.getLogger(logger_name)
    child.setLevel(level)
    child.propagate = True
    # Remove uvicorn/fastapi pre-configured non-pytest handlers so records do not
    # bypass the root RotatingFileHandler or get emitted twice.
    kept: list[logging.Handler] = []
    for handler in list(child.handlers):
        if _is_pytest_handler(handler):
            kept.append(handler)
        elif _is_managed_handler(handler):
            try:
                handler.flush()
                handler.close()
            except Exception:
                pass
    child.handlers = kept


def setup_logging(
    log_dir: Optional[Path] = None,
    log_file: Optional[str] = None,
    log_level: Optional[str] = None,
    force: bool = False,
) -> Path:
    """
    Configure persistent rotating file logging and console logging idempotently.

    Configures the root logger as well as uvicorn, uvicorn.access, uvicorn.error,
    fastapi, and app.* loggers to write to both console and a RotatingFileHandler.
    """
    target_dir = Path(log_dir) if log_dir is not None else settings.resolved_log_dir
    target_file = log_file if log_file is not None else settings.LOG_FILE
    level_name = (log_level if log_level is not None else settings.LOG_LEVEL).strip().upper()
    level = getattr(logging, level_name, logging.INFO)

    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = (target_dir / target_file).resolve()

    root_logger = logging.getLogger()
    existing_file_handlers = [
        h
        for h in root_logger.handlers
        if _is_managed_handler(h) and isinstance(h, RotatingFileHandler)
    ]
    existing_console_handlers = [
        h
        for h in root_logger.handlers
        if _is_managed_handler(h)
        and isinstance(h, logging.StreamHandler)
        and not isinstance(h, RotatingFileHandler)
    ]

    already_configured = (
        not force
        and len(existing_file_handlers) == 1
        and len(existing_console_handlers) == 1
        and Path(existing_file_handlers[0].baseFilename).resolve() == target_path
        and root_logger.level == level
    )

    if already_configured:
        for name in TARGET_LOGGERS:
            _configure_child_logger(name, level)
        return target_path

    _remove_managed_handlers(root_logger)

    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    setattr(console_handler, MANAGED_HANDLER_ATTR, True)

    file_handler = RotatingFileHandler(
        filename=str(target_path),
        maxBytes=settings.LOG_MAX_BYTES,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    setattr(file_handler, MANAGED_HANDLER_ATTR, True)

    root_logger.setLevel(level)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    for name in TARGET_LOGGERS:
        _configure_child_logger(name, level)

    return target_path
