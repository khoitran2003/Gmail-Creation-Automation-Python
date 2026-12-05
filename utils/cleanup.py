import shutil
import time
from pathlib import Path
from typing import Any, Dict, Optional, Union

from DrissionPage import ChromiumPage

from config.settings import CLEANUP_PROFILE_ON_EXIT


def close_browser(page: Optional[ChromiumPage]) -> bool:
    """Safely quit a ChromiumPage instance without raising on already-closed sessions."""
    if page is None:
        return True
    try:
        page.quit()
        return True
    except Exception:
        return False


def remove_profile_dir(
    profile_path: Optional[Union[Path, str]],
    retries: int = 3,
    delay: float = 0.5,
) -> bool:
    """Safely remove a temporary session profile directory."""
    if profile_path is None:
        return True

    target = Path(profile_path)
    if not target.exists():
        return True

    for attempt in range(retries):
        try:
            shutil.rmtree(target)
            return True
        except Exception:
            if attempt < retries - 1:
                time.sleep(delay)
    return not target.exists()


def cleanup_session(
    page: Optional[ChromiumPage],
    profile_path: Optional[Union[Path, str]] = None,
    remove_profile: bool = CLEANUP_PROFILE_ON_EXIT,
) -> Dict[str, Any]:
    """Close browser cleanly and optionally delete the session's profile directory."""
    browser_closed = close_browser(page)
    profile_removed = False
    if remove_profile and profile_path is not None:
        profile_removed = remove_profile_dir(profile_path)

    return {
        "browser_closed": browser_closed,
        "profile_removed": profile_removed,
    }
