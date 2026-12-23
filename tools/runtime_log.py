"""Bounded, metadata-only logs for the host-side tools."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parents[1] / "logs"


def runtime_log(name, directory=LOG_DIR):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (name + ".log")
    logger = logging.getLogger(str(path))
    if not logger.handlers:
        handler = RotatingFileHandler(path, maxBytes=1024 * 1024, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
