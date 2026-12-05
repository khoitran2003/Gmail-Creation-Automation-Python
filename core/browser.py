import socket
import uuid
from pathlib import Path
from typing import Optional, Tuple

from DrissionPage import ChromiumOptions, ChromiumPage

from config.settings import (
    DEFAULT_TIMEOUT,
    PROFILES_DIR,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)


def _get_free_port() -> int:
    """Allocate an available localhost TCP port for an isolated Chromium session."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def get_session_profile_path(session_id: str) -> Path:
    """Return an isolated user_data_path directory for the given session."""
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    profile_path = PROFILES_DIR / f"session_{session_id}"
    profile_path.mkdir(parents=True, exist_ok=True)
    return profile_path


def build_chromium_options(
    session_id: str,
    window_size: Optional[Tuple[int, int]] = None,
) -> Tuple[ChromiumOptions, Path]:
    """Build clean ChromiumOptions without headless mode or spoofed User-Agent."""
    profile_path = get_session_profile_path(session_id)
    width, height = window_size or (WINDOW_WIDTH, WINDOW_HEIGHT)

    options = ChromiumOptions()
    options.set_local_port(_get_free_port())
    options.set_user_data_path(str(profile_path))
    options.set_argument("--disable-blink-features=AutomationControlled")
    options.set_argument(f"--window-size={width},{height}")
    options.set_argument("--no-first-run")
    options.set_argument("--no-default-browser-check")

    return options, profile_path


def create_browser(
    session_id: Optional[str] = None,
    window_size: Optional[Tuple[int, int]] = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> Tuple[ChromiumPage, str, Path]:
    """Initialize a ChromiumPage bound to an isolated session profile."""
    sid = session_id or uuid.uuid4().hex[:10]
    options, profile_path = build_chromium_options(sid, window_size=window_size)

    page = ChromiumPage(addr_or_opts=options)
    page.set.timeouts(base=timeout)
    return page, sid, profile_path
