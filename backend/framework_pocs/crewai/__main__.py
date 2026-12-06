import argparse
import asyncio
import json
import logging
import sys
import os
from contextlib import redirect_stdout

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")
from pathlib import Path

from .models import Decision



def main() -> None:
    parser = argparse.ArgumentParser(description="Start or review a travel workflow using JSON from stdin")
    parser.add_argument("action", choices=["start", "review"])
    parser.add_argument("--store", type=Path, default=Path(".travel-genie/crewai"))
    parser.add_argument("--model", help="Explicitly enable model-backed tasks for a new trip")
    args = parser.parse_args()
    os.environ.setdefault("CREWAI_STORAGE_DIR", str((args.store / "runtime").resolve()))
    from .service import advance

    logging.basicConfig(level=logging.INFO)
    try:
        payload = json.load(sys.stdin)
        if args.action == "start":
            with redirect_stdout(sys.stderr):
                state = asyncio.run(advance(args.store, request=payload, model=args.model))
        else:
            with redirect_stdout(sys.stderr):
                state = asyncio.run(advance(args.store, decision=Decision.model_validate(payload)))
        print(json.dumps({**state.model_dump(mode="json"), "content_hash": state.content_hash}))
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()


