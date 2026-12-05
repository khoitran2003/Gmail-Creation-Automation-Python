from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROFILES_DIR = BASE_DIR / "profiles"
OUTPUT_DIR = BASE_DIR / "output"

# Profile lifecycle: True deletes session profile on exit; False keeps it for debugging
CLEANUP_PROFILE_ON_EXIT = True

# Random delay bounds (seconds)
DELAY_MIN = 0.8
DELAY_MAX = 2.4
TYPING_DELAY_MIN = 0.04
TYPING_DELAY_MAX = 0.14

# Default element/page timeout (seconds)
DEFAULT_TIMEOUT = 15

# Common desktop viewport/window size
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 800

# Google Account signup entry URL
SIGNUP_URL = (
    "https://accounts.google.com/signup/v2/createaccount"
    "?flowName=GlifWebSignIn&flowEntry=SignUp"
)
