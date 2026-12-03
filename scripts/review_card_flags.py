"""List and clear player-reported card flags after grooming."""

import argparse
import sys
from pathlib import Path


ROOT = Path(__file__).parents[1]
if str(ROOT) not in sys.path:  # keep `uv run python scripts/...` working
    sys.path.insert(0, str(ROOT))

from chrono_groove.flags import FLAGS_PATH, clear_flag, read_flags  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List or clear player-reported card flags.")
    parser.add_argument("--path", type=Path, default=FLAGS_PATH)
    parser.add_argument("--list", action="store_true", help="list open flags (default)")
    parser.add_argument("--clear", metavar="DECK_ID:CARD_ID", help="clear one open flag")
    parser.add_argument("--resolution", default="", help="what was fixed or decided when clearing")
    args = parser.parse_args(argv)

    if args.clear:
        if ":" not in args.clear:
            parser.error("--clear expects DECK_ID:CARD_ID")
        deck_id, card_id = args.clear.split(":", 1)
        if not clear_flag(deck_id, card_id, args.resolution, path=args.path):
            print(f"No open flag for {deck_id}:{card_id}")
            return 1
        print(f"Cleared {deck_id}:{card_id}")
        return 0

    open_flags = [row for row in read_flags(args.path) if row.get("status") == "open"]
    if not open_flags:
        print("No open card flags.")
        return 0
    for row in open_flags:
        print(
            f"{row['deck_id']}:{row['card_id']} | {row['year']} | {row['card_title']} | "
            f"{row['outcome']} | {row['flagged_at']} | {row['reason']}"
        )
    print(f"{len(open_flags)} open flag(s). Clear with --clear DECK_ID:CARD_ID --resolution \"...\"")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
