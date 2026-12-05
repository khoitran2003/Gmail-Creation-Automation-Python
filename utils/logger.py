import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from config.settings import OUTPUT_DIR

SESSIONS_LOG_FILE = OUTPUT_DIR / "sessions.jsonl"


class SessionStatus:
    SUCCESS = "success"
    PHONE_VERIFICATION_REQUIRED = "phone_verification_required"
    CAPTCHA_ENCOUNTERED = "captcha_encountered"
    SELECTOR_ERROR = "selector_error"
    ABORTED = "aborted"
    DRY_RUN = "dry_run"


@dataclass
class SessionRecord:
    timestamp: str
    session_id: str
    email: str
    username: str
    status: str
    step: str
    detail: str = ""
    cleanup: Optional[Dict[str, Any]] = None


def get_logger(name: str = "gmail_automation") -> logging.Logger:
    """Return a configured console logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-7s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.propagate = False
    return logger


def record_session_result(
    session_id: str,
    email: str,
    username: str,
    status: str,
    step: str,
    detail: str = "",
    cleanup: Optional[Dict[str, Any]] = None,
    log_file: Path = SESSIONS_LOG_FILE,
) -> Path:
    """Append a structured session outcome record to output/sessions.jsonl."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    record = SessionRecord(
        timestamp=datetime.now(timezone.utc).isoformat(),
        session_id=session_id,
        email=email,
        username=username,
        status=status,
        step=step,
        detail=detail,
        cleanup=cleanup,
    )
    with log_file.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")
    return log_file
