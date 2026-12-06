import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

from .models import Decision
from .service import advance


def main() -> None:
    parser = argparse.ArgumentParser(description="Start or review a travel workflow using JSON from stdin")
    parser.add_argument("action", choices=["start", "review"])
    parser.add_argument("--store", type=Path, default=Path(".travel-genie/autogen"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        payload = json.load(sys.stdin)
        if args.action == "start":
            state = asyncio.run(advance(args.store, request=payload))
        else:
            state = asyncio.run(advance(args.store, decision=Decision.model_validate(payload)))
        print(json.dumps({**state.model_dump(mode="json"), "content_hash": state.content_hash}))
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()

