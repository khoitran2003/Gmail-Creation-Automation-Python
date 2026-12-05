import argparse
import time

from core.flow_runner import run_session
from utils.logger import get_logger


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="DrissionPage Gmail signup flow runner (0-cost personal tool)."
    )
    parser.add_argument(
        "--count",
        type=int,
        default=1,
        help="Number of sequential sessions to run (default: 1).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Verify browser, profile isolation, data generator, and cleanup without submitting Google's form.",
    )
    parser.add_argument(
        "--keep-profile",
        action="store_true",
        help="Keep profiles/session_<id> directory after session ends for debugging.",
    )
    parser.add_argument(
        "--delay-between",
        type=float,
        default=3.0,
        help="Seconds to wait between sessions when --count > 1 (default: 3.0).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    logger = get_logger()
    count = max(1, args.count)

    results = []
    try:
        for idx in range(count):
            logger.info("Starting session %d/%d", idx + 1, count)
            res = run_session(
                keep_profile=args.keep_profile,
                dry_run=args.dry_run,
            )
            results.append(res)
            if idx < count - 1 and args.delay_between > 0:
                time.sleep(args.delay_between)
    except KeyboardInterrupt:
        logger.warning("Batch interrupted by user (Ctrl+C). Exiting cleanly.")
        return 130

    logger.info("Batch finished: %d session(s) recorded.", len(results))
    for res in results:
        logger.info(
            "  - session=%s status=%s step=%s email=%s",
            res.session_id,
            res.status,
            res.step,
            res.email,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
