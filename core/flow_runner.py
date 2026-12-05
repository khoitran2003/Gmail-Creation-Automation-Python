import json
import random
import time
from dataclasses import dataclass
from typing import Iterable, Optional

from DrissionPage import ChromiumPage
from DrissionPage.errors import (
    BrowserConnectError,
    CanNotClickError,
    NoRectError,
    PageDisconnectedError,
    WaitTimeoutError,
)

from config.selectors import (
    BIRTHDAY_GENDER_STEP_SELECTORS,
    COMMON_SELECTORS,
    NAME_STEP_SELECTORS,
    PASSWORD_STEP_SELECTORS,
    USERNAME_STEP_SELECTORS,
    VERIFICATION_AND_SKIP_SELECTORS,
)
from config.settings import (
    DEFAULT_TIMEOUT,
    DELAY_MAX,
    DELAY_MIN,
    SIGNUP_URL,
    TYPING_DELAY_MAX,
    TYPING_DELAY_MIN,
)
from core.browser import create_browser
from core.generator import AccountProfile, generate_profile, generate_username
from utils.cleanup import cleanup_session
from utils.logger import SessionStatus, get_logger, record_session_result


@dataclass
class FlowResult:
    session_id: str
    email: str
    username: str
    status: str
    step: str
    detail: str = ""


class FlowStepError(Exception):
    """Raised when an expected element or step cannot be completed."""

    def __init__(self, step: str, status: str, detail: str):
        super().__init__(detail)
        self.step = step
        self.status = status
        self.detail = detail


def _page_snapshot(page: Optional[ChromiumPage]) -> str:
    """Compact DOM summary (url, headings, visible labels) for selector_error diagnostics."""
    if page is None:
        return ""
    js = """
    const vis = e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
        return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
    const t = e => (e.innerText || e.value || '').trim().slice(0, 40);
    const heads = [...document.querySelectorAll('h1,h2')].filter(vis).map(t);
    const inputs = [...document.querySelectorAll('input,select')].filter(vis)
        .map(e => (e.type||e.tagName) + ':' + (e.name || e.id || '') + ':' + (e.getAttribute('aria-label') || e.placeholder || ''));
    const radios = [...document.querySelectorAll('[role=radio],input[type=radio]')].filter(vis)
        .map(e => (e.getAttribute('aria-label') || t(e) || e.value || '').slice(0, 40));
    const btns = [...document.querySelectorAll('button,[role=button]')].filter(vis).map(t).filter(Boolean);
    const combos = [...document.querySelectorAll('[role=combobox],select')].filter(vis)
        .map(e => (e.id || e.getAttribute('aria-label') || '') + '=' + t(e));
    const errs = [...document.querySelectorAll('[aria-live],[role=alert],.o6cuMc,.Ekjuhf')]
        .filter(vis).map(t).filter(Boolean);
    return JSON.stringify({url: location.href.split('?')[0], heads, inputs, combos, errs, radios, btns});
    """
    try:
        return str(page.run_js(js))[:900]
    except Exception as exc:  # noqa: BLE001
        try:
            return f"url={page.url} (snapshot failed: {exc})"
        except Exception:
            return f"snapshot failed: {exc}"


def _pause(min_s: float = DELAY_MIN, max_s: float = DELAY_MAX) -> None:
    time.sleep(random.uniform(min_s, max_s))


def _safe_click(element) -> None:
    try:
        element.scroll.to_see()
    except Exception:
        pass
    try:
        element.click()
    except (NoRectError, CanNotClickError):
        element.click(by_js=True)


def _human_type(element, text: str) -> None:
    try:
        element.scroll.to_see()
    except Exception:
        pass
    element.clear()
    for ch in text:
        element.input(ch, clear=False)
        time.sleep(random.uniform(TYPING_DELAY_MIN, TYPING_DELAY_MAX))


def _find_first(
    page: ChromiumPage,
    locators: Iterable[str],
    timeout: float = 2.5,
):
    for locator in locators:
        try:
            ele = page.ele(locator, timeout=timeout)
            if ele:
                return ele
        except Exception:
            continue
    return None


def _click_first(
    page: ChromiumPage,
    locators: Iterable[str],
    timeout: float = 2.5,
) -> bool:
    ele = _find_first(page, locators, timeout=timeout)
    if ele is None:
        return False
    _safe_click(ele)
    return True


def _detect_captcha(page: ChromiumPage) -> bool:
    for locator in VERIFICATION_AND_SKIP_SELECTORS["captcha_indicators"]:
        try:
            ele = page.ele(locator, timeout=0.4)
            if ele and ele.states.is_displayed:
                return True
        except Exception:
            continue
    return False


def _ensure_page_alive(page: ChromiumPage, step: str) -> None:
    try:
        if not page.states.is_alive:
            raise FlowStepError(
                step=step,
                status=SessionStatus.ABORTED,
                detail="Browser window was closed or disconnected.",
            )
    except PageDisconnectedError as exc:
        raise FlowStepError(
            step=step,
            status=SessionStatus.ABORTED,
            detail=f"Browser disconnected during step '{step}': {exc}",
        ) from exc


def _click_next(page: ChromiumPage, step: str) -> None:
    if not _click_first(page, COMMON_SELECTORS["next_buttons"], timeout=3.0):
        raise FlowStepError(
            step=step,
            status=SessionStatus.SELECTOR_ERROR,
            detail="Could not locate Next button.",
        )


def _step_name(page: ChromiumPage, profile: AccountProfile) -> None:
    first_ele = page.ele(NAME_STEP_SELECTORS["first_name"], timeout=DEFAULT_TIMEOUT)
    last_ele = page.ele(NAME_STEP_SELECTORS["last_name"], timeout=DEFAULT_TIMEOUT)
    if not first_ele or not last_ele:
        raise FlowStepError("name", SessionStatus.SELECTOR_ERROR, "Name fields not found.")

    _human_type(first_ele, profile.first_name)
    _pause(0.3, 0.7)
    _human_type(last_ele, profile.last_name)
    _pause(0.4, 0.9)
    _click_next(page, "name")


def _select_dropdown(
    page: ChromiumPage,
    dropdown_ele,
    native_value: str,
    option_locators: Iterable[str],
    step: str,
    field_name: str,
) -> None:
    if (dropdown_ele.tag or "").lower() == "select":
        dropdown_ele.select.by_value(str(native_value))
        return

    _safe_click(dropdown_ele)
    _pause(0.3, 0.6)

    opt_ele = _find_first(page, option_locators, timeout=4.0)
    if not opt_ele:
        raise FlowStepError(
            step,
            SessionStatus.SELECTOR_ERROR,
            f"{field_name} option '{native_value}' not found.",
        )
    _safe_click(opt_ele)


_GENDER_HINTS = ["Gender", "Giới tính"]


def _gender_selected(page: ChromiumPage) -> bool:
    js = """
    const hints = JSON.parse(arguments[0]);
    for (const e of document.querySelectorAll('[role=combobox],select')) {
        const lines = (e.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean);
        if (lines.length && hints.includes(lines[0])) return lines.length > 1;
    }
    return true;
    """
    try:
        return bool(page.run_js(js, json.dumps(_GENDER_HINTS)))
    except Exception:
        return False


def _gender_fallback(page: ChromiumPage, labels: list) -> None:
    """Open the visible Gender combobox and click the option by its text."""
    js_open = """
    const hints = JSON.parse(arguments[0]);
    for (const e of document.querySelectorAll('[role=combobox]')) {
        const first = (e.innerText || '').split('\\n')[0].trim();
        if (hints.includes(first)) { e.click(); return true; }
    }
    return false;
    """
    js_pick = """
    const labels = JSON.parse(arguments[0]);
    const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
    for (const o of document.querySelectorAll('[role=option]')) {
        const t = (o.innerText || '').trim();
        if (vis(o) && labels.some(l => t === l || t.includes(l))) { o.click(); return t; }
    }
    return null;
    """
    if not page.run_js(js_open, json.dumps(_GENDER_HINTS)):
        return
    _pause(0.5, 0.9)
    page.run_js(js_pick, json.dumps(list(labels) or ["Rather not say"]))


def _step_birthday_and_gender(page: ChromiumPage, profile: AccountProfile) -> None:
    month_dd = page.ele(
        BIRTHDAY_GENDER_STEP_SELECTORS["month_dropdown"], timeout=DEFAULT_TIMEOUT
    )
    if not month_dd:
        raise FlowStepError(
            "birthday_gender", SessionStatus.SELECTOR_ERROR, "Month dropdown not found."
        )
    month_opt_loc = BIRTHDAY_GENDER_STEP_SELECTORS["month_option_xpath"].format(
        month=profile.birth_month
    )
    _select_dropdown(
        page,
        month_dd,
        str(profile.birth_month),
        [month_opt_loc],
        "birthday_gender",
        "Month",
    )
    _pause(0.2, 0.5)

    day_ele = page.ele(BIRTHDAY_GENDER_STEP_SELECTORS["day_input"], timeout=5)
    year_ele = page.ele(BIRTHDAY_GENDER_STEP_SELECTORS["year_input"], timeout=5)
    if not day_ele or not year_ele:
        raise FlowStepError(
            "birthday_gender", SessionStatus.SELECTOR_ERROR, "Day/Year inputs not found."
        )
    _human_type(day_ele, str(profile.birth_day))
    _pause(0.2, 0.5)
    _human_type(year_ele, str(profile.birth_year))
    _pause(0.3, 0.6)

    gender_dd = page.ele(BIRTHDAY_GENDER_STEP_SELECTORS["gender_dropdown"], timeout=5)
    if not gender_dd:
        raise FlowStepError(
            "birthday_gender", SessionStatus.SELECTOR_ERROR, "Gender dropdown not found."
        )
    gender_val = BIRTHDAY_GENDER_STEP_SELECTORS["gender_data_values"].get(
        profile.gender, "3"
    )
    fallback_labels = BIRTHDAY_GENDER_STEP_SELECTORS["gender_text_fallbacks"].get(
        profile.gender, []
    )
    gender_locators = [
        BIRTHDAY_GENDER_STEP_SELECTORS["gender_option_by_value_xpath"].format(
            value=gender_val
        )
    ] + [
        f"xpath://li[@role='option' and .//span[contains(text(), '{lbl}')]]"
        for lbl in fallback_labels
    ]
    _select_dropdown(
        page,
        gender_dd,
        gender_val,
        gender_locators,
        "birthday_gender",
        "Gender",
    )
    _pause(0.4, 0.9)
    if not _gender_selected(page):
        _gender_fallback(page, fallback_labels)
        _pause(0.4, 0.8)
    _click_next(page, "birthday_gender")
    _pause(1.0, 1.6)
    for _ in range(6):
        if "birthdaygender" not in (page.url or ""):
            break
        time.sleep(0.5)
    if "birthdaygender" in (page.url or ""):
        raise FlowStepError(
            "birthday_gender",
            SessionStatus.SELECTOR_ERROR,
            "Stuck on birthday/gender step after clicking Next.",
        )


def _step_username(page: ChromiumPage, profile: AccountProfile) -> str:
    _pause(1.2, 2.0)
    if _detect_captcha(page):
        raise FlowStepError(
            "username",
            SessionStatus.CAPTCHA_ENCOUNTERED,
            "CAPTCHA detected before username step.",
        )
    if page.ele(VERIFICATION_AND_SKIP_SELECTORS["phone_input"], timeout=1.0):
        raise FlowStepError(
            "username",
            SessionStatus.PHONE_VERIFICATION_REQUIRED,
            "Phone verification requested before username step.",
        )

    if _click_first(page, USERNAME_STEP_SELECTORS["create_own_options"], timeout=3.0):
        _pause(0.5, 0.9)

    current_username = profile.username
    for attempt in range(3):
        username_ele = _find_first(
            page, USERNAME_STEP_SELECTORS["username_inputs"], timeout=5.0
        )
        if not username_ele:
            if _detect_captcha(page):
                raise FlowStepError(
                    "username",
                    SessionStatus.CAPTCHA_ENCOUNTERED,
                    "CAPTCHA detected while locating username field.",
                )
            if page.ele(VERIFICATION_AND_SKIP_SELECTORS["phone_input"], timeout=1.0):
                raise FlowStepError(
                    "username",
                    SessionStatus.PHONE_VERIFICATION_REQUIRED,
                    "Phone verification requested instead of username field.",
                )
            raise FlowStepError(
                "username", SessionStatus.SELECTOR_ERROR, "Username field not found."
            )
        _human_type(username_ele, current_username)
        _pause(0.4, 0.8)
        _click_next(page, "username")
        _pause(1.0, 1.6)

        if page.ele(PASSWORD_STEP_SELECTORS["password_input"], timeout=2.5):
            return current_username

        err_ele = page.ele(USERNAME_STEP_SELECTORS["username_error"], timeout=1.0)
        if err_ele and err_ele.text.strip() and attempt < 2:
            current_username = generate_username(profile.first_name, profile.last_name)
            continue
        break

    raise FlowStepError(
        "username",
        SessionStatus.SELECTOR_ERROR,
        "Could not advance past username step (taken or selector changed).",
    )


def _step_password(page: ChromiumPage, profile: AccountProfile) -> None:
    pw_ele = page.ele(PASSWORD_STEP_SELECTORS["password_input"], timeout=DEFAULT_TIMEOUT)
    confirm_ele = page.ele(
        PASSWORD_STEP_SELECTORS["confirm_password_input"], timeout=DEFAULT_TIMEOUT
    )
    if not pw_ele or not confirm_ele:
        raise FlowStepError(
            "password", SessionStatus.SELECTOR_ERROR, "Password fields not found."
        )

    _human_type(pw_ele, profile.password)
    _pause(0.3, 0.6)
    _human_type(confirm_ele, profile.password)
    _pause(0.4, 0.9)
    _click_next(page, "password")


def _step_verification_or_skip(page: ChromiumPage) -> None:
    _pause(1.2, 2.2)
    if _detect_captcha(page):
        raise FlowStepError(
            "verification",
            SessionStatus.CAPTCHA_ENCOUNTERED,
            "CAPTCHA detected; stopping session safely.",
        )

    # Try skipping optional phone/recovery steps if Skip button is available
    for _ in range(2):
        if _click_first(
            page, VERIFICATION_AND_SKIP_SELECTORS["skip_buttons"], timeout=2.0
        ):
            _pause(1.0, 1.8)
            continue
        break

    if page.ele(VERIFICATION_AND_SKIP_SELECTORS["phone_input"], timeout=2.0):
        raise FlowStepError(
            "phone_verification",
            SessionStatus.PHONE_VERIFICATION_REQUIRED,
            "Mandatory phone verification required with no Skip option.",
        )


def _step_agree_terms(page: ChromiumPage) -> None:
    _pause(1.2, 2.0)
    if _detect_captcha(page):
        raise FlowStepError(
            "terms",
            SessionStatus.CAPTCHA_ENCOUNTERED,
            "CAPTCHA detected before Terms agreement.",
        )
    if page.ele(VERIFICATION_AND_SKIP_SELECTORS["phone_input"], timeout=1.0):
        raise FlowStepError(
            "terms",
            SessionStatus.PHONE_VERIFICATION_REQUIRED,
            "Phone verification requested before Terms agreement.",
        )

    # Handle intermediate "Review your account info" screen if shown before Terms
    agree_ele = _find_first(page, COMMON_SELECTORS["agree_buttons"], timeout=2.5)
    if not agree_ele:
        if _click_first(page, COMMON_SELECTORS["next_buttons"], timeout=3.0):
            _pause(1.5, 2.5)
            if _detect_captcha(page):
                raise FlowStepError(
                    "terms",
                    SessionStatus.CAPTCHA_ENCOUNTERED,
                    "CAPTCHA detected after Review step.",
                )
            if page.ele(VERIFICATION_AND_SKIP_SELECTORS["phone_input"], timeout=1.0):
                raise FlowStepError(
                    "terms",
                    SessionStatus.PHONE_VERIFICATION_REQUIRED,
                    "Phone verification requested after Review step.",
                )

    try:
        page.scroll.to_bottom()
    except Exception:
        pass
    _pause(0.5, 1.0)

    agree_ele = _find_first(page, COMMON_SELECTORS["agree_buttons"], timeout=6.0)
    if not agree_ele:
        if "crossflowverification" in (page.url or ""):
            raise FlowStepError(
                "terms",
                SessionStatus.PHONE_VERIFICATION_REQUIRED,
                "Google requires phone/QR verification (crossflowverification).",
            )
        raise FlowStepError(
            "terms",
            SessionStatus.SELECTOR_ERROR,
            "Agree button not found on Terms step.",
        )
    _safe_click(agree_ele)

    # Post-agree check for any follow-up challenge or phone verification
    _pause(2.5, 4.0)
    if _detect_captcha(page):
        raise FlowStepError(
            "terms",
            SessionStatus.CAPTCHA_ENCOUNTERED,
            "CAPTCHA detected after clicking Agree.",
        )
    if page.ele(VERIFICATION_AND_SKIP_SELECTORS["phone_input"], timeout=1.5):
        raise FlowStepError(
            "terms",
            SessionStatus.PHONE_VERIFICATION_REQUIRED,
            "Phone verification requested after clicking Agree.",
        )


def run_session(
    session_id: Optional[str] = None,
    keep_profile: bool = False,
    dry_run: bool = False,
) -> FlowResult:
    """Execute one isolated signup session (or dry-run) with guaranteed cleanup."""
    logger = get_logger()
    profile = generate_profile()
    page: Optional[ChromiumPage] = None
    sid = session_id or ""
    profile_path = None

    status = SessionStatus.ABORTED
    step = "init"
    detail = ""
    final_username = profile.username
    final_email = profile.email

    try:
        page, sid, profile_path = create_browser(session_id=session_id)
        logger.info("[%s] Session started (profile=%s)", sid, profile_path)

        if dry_run:
            step = "dry_run"
            page.get("about:blank")
            webdriver_flag = page.run_js("return navigator.webdriver;")
            status = SessionStatus.DRY_RUN
            detail = (
                f"Dry-run OK; generated={final_email}, "
                f"navigator.webdriver={webdriver_flag}"
            )
            logger.info("[%s] %s", sid, detail)
        else:
            step = "navigate"
            loaded = page.get(
                SIGNUP_URL, retry=1, interval=1.5, timeout=DEFAULT_TIMEOUT
            )
            _ensure_page_alive(page, step)
            if not loaded:
                raise FlowStepError(
                    "navigate",
                    SessionStatus.ABORTED,
                    "Failed to load signup page (network error or timeout).",
                )
            _pause(1.2, 2.2)

            first_ready = page.ele(
                NAME_STEP_SELECTORS["first_name"], timeout=DEFAULT_TIMEOUT
            )
            if not first_ready:
                if _detect_captcha(page):
                    raise FlowStepError(
                        "navigate",
                        SessionStatus.CAPTCHA_ENCOUNTERED,
                        "CAPTCHA challenge detected on initial page load.",
                    )
                raise FlowStepError(
                    "navigate",
                    SessionStatus.SELECTOR_ERROR,
                    "Signup form (firstName) did not appear after page load.",
                )

            step = "name"
            _ensure_page_alive(page, step)
            _step_name(page, profile)
            _pause()

            step = "birthday_gender"
            _ensure_page_alive(page, step)
            _step_birthday_and_gender(page, profile)
            _pause()

            step = "username"
            _ensure_page_alive(page, step)
            final_username = _step_username(page, profile)
            final_email = f"{final_username}@gmail.com"
            _pause()

            step = "password"
            _ensure_page_alive(page, step)
            _step_password(page, profile)

            step = "verification"
            _ensure_page_alive(page, step)
            _step_verification_or_skip(page)

            step = "terms"
            _ensure_page_alive(page, step)
            _step_agree_terms(page)

            status = SessionStatus.SUCCESS
            detail = "Completed signup flow steps."
            logger.info("[%s] %s (%s)", sid, detail, final_email)

    except KeyboardInterrupt:
        status = SessionStatus.ABORTED
        detail = f"Interrupted by user (Ctrl+C) at step '{step}'."
        logger.warning("[%s] %s", sid or "uninitialized", detail)
        raise
    except FlowStepError as exc:
        step = exc.step
        status = exc.status
        detail = exc.detail
        if status == SessionStatus.SELECTOR_ERROR:
            detail = f"{detail} | DOM: {_page_snapshot(page)}"
        logger.warning("[%s] Stopped at step '%s' (%s): %s", sid, step, status, detail)
    except (PageDisconnectedError, BrowserConnectError) as exc:
        status = SessionStatus.ABORTED
        detail = f"Browser disconnected at step '{step}': {exc}"
        logger.warning("[%s] %s", sid or "uninitialized", detail)
    except (WaitTimeoutError, TimeoutError, NoRectError, CanNotClickError) as exc:
        status = SessionStatus.SELECTOR_ERROR
        detail = (
            f"Element interaction/timeout error at step '{step}': {exc}"
            f" | DOM: {_page_snapshot(page)}"
        )
        logger.warning("[%s] %s", sid or "uninitialized", detail)
    except Exception as exc:
        status = SessionStatus.ABORTED
        detail = f"Unexpected error at step '{step}': {exc}"
        logger.error("[%s] %s", sid, detail)
    finally:
        cleanup_info = cleanup_session(
            page,
            profile_path=profile_path,
            remove_profile=not keep_profile,
        )
        record_session_result(
            session_id=sid or "uninitialized",
            email=final_email,
            username=final_username,
            status=status,
            step=step,
            detail=detail,
            cleanup=cleanup_info,
        )
        logger.info("[%s] Cleanup finished: %s", sid or "uninitialized", cleanup_info)

    return FlowResult(
        session_id=sid or "uninitialized",
        email=final_email,
        username=final_username,
        status=status,
        step=step,
        detail=detail,
    )
