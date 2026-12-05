# Project Overview
Modular browser automation boilerplate built with Python 3.14 and DrissionPage.

## Architecture
- `config/`: Runtime settings and multi-language DOM selector registry.
- `core/`: Isolated Chromium profile lifecycle (`browser.py`), synthetic test data (`generator.py`), and step orchestrator with safe-stop checks (`flow_runner.py`).
- `utils/`: Process/profile teardown (`cleanup.py`) and JSONL session logging (`logger.py`).

## Conventions
- Always run `cleanup_session()` in `finally` blocks so `profiles/` stays empty.
- Stop execution cleanly whenever platform verification or CAPTCHA challenges appear.
