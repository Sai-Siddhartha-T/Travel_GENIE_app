from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
import sys

from dotenv import load_dotenv

from .config import load_evaluation_settings
from .controller import FRAMEWORKS, apply_review, evaluation_python, run_live
from .providers import run_provider_preflight
from .scenarios import load_scenarios


ROOT = Path(__file__).resolve().parents[2]
PROVIDER_NAMES = ("groq", "gemini", "ollama")


def main() -> None:
    load_dotenv(ROOT / ".env", override=False)
    parser = argparse.ArgumentParser(description="Travel-Genie framework evaluation")
    subparsers = parser.add_subparsers(dest="command", required=True)

    preflight = subparsers.add_parser(
        "preflight", help="Check configured provider access and model capabilities"
    )
    preflight.add_argument("--provider", choices=PROVIDER_NAMES, required=True)
    preflight.add_argument(
        "--remote",
        action="store_true",
        help="Send a metadata-only provider request; does not generate model output",
    )
    preflight.set_defaults(action="preflight")

    run = subparsers.add_parser("run", help="Run selected provider/framework scenarios")
    run.add_argument("--live", action="store_true", help="Enable model inference")
    run.add_argument("--dry-run", action="store_true", help="Show bounded request counts only")
    selection = run.add_mutually_exclusive_group()
    selection.add_argument("--provider", choices=PROVIDER_NAMES)
    selection.add_argument(
        "--all-enabled",
        action="store_true",
        help="Explicitly select every enabled provider",
    )
    run.add_argument("--framework", action="append", choices=FRAMEWORKS, dest="frameworks")
    run.add_argument("--scenario", action="append", dest="scenarios")
    run.add_argument(
        "--confirm-free-tier",
        action="store_true",
        help="Confirm the selected cloud account is restricted to free-tier use",
    )
    run.add_argument("--retry-failed", action="store_true")
    run.add_argument(
        "--retry-unknown-outcome",
        action="store_true",
        help="Allow a new request after an interrupted request with unknown outcome",
    )
    run.add_argument("--output", type=Path)
    run.set_defaults(action="run")

    review = subparsers.add_parser("review", help="Approve, reject, or revise a persisted proposal")
    review.add_argument("--workflow-id", required=True)
    review.add_argument("--version", required=True, type=int)
    review.add_argument("--content-hash", required=True)
    review.add_argument("--decision", required=True, choices=["approve", "reject", "modify"])
    review.add_argument("--feedback", default="")
    review.add_argument("--revision-file", type=Path)
    review.set_defaults(action="review")

    args = parser.parse_args()
    try:
        if args.action == "preflight":
            settings = load_evaluation_settings()
            provider_spec = settings.providers[args.provider]
            report = run_provider_preflight(
                provider_spec, os.environ, remote=args.remote
            )
            report["free_tier_only_policy"] = settings.free_tier_only
            report["max_preflight_inference_requests_per_model"] = (
                settings.max_preflight_requests_per_model
            )
            report["evaluation_environments"] = {
                framework: evaluation_python(framework).is_file()
                for framework in FRAMEWORKS
            }
            report["live_eligible_scenarios"] = [
                scenario.scenario_id for scenario in load_scenarios()
                if scenario.live_eligible
            ]
            print(json.dumps(report, indent=2))
            return

        if args.action == "run":
            if args.live == args.dry_run:
                parser.error("run requires exactly one of --live or --dry-run")
            settings = load_evaluation_settings()
            if args.all_enabled:
                providers = [
                    name for name, spec in settings.providers.items() if spec.enabled
                ]
            else:
                providers = [args.provider or settings.default_provider]
            report = asyncio.run(run_live(
                args.scenarios,
                args.output,
                provider_names=providers,
                framework_names=args.frameworks,
                dry_run=args.dry_run,
                confirm_free_tier=args.confirm_free_tier,
                retry_failed=args.retry_failed,
                retry_unknown_outcome=args.retry_unknown_outcome,
            ))
            print(json.dumps({
                "execution_mode": report["execution_mode"],
                "provider_plan": report.get("provider_plan"),
                "providers": {
                    name: {
                        "ready_for_evaluation": data.get("preflight", {}).get(
                            "ready_for_evaluation"
                        ),
                        "requests_consumed": data.get("requests_consumed", 0),
                        "rate_limit_responses": data.get("rate_limit_responses", 0),
                    }
                    for name, data in report.get("providers", {}).items()
                },
                "result_count": len(report["results"]),
                "reason": report.get("reason"),
                "output": str(
                    args.output
                    or Path(__file__).with_name("results") / "latest.json"
                ),
            }, indent=2))
            if report["execution_mode"] == "not_run":
                raise SystemExit(2)
            return

        revision = args.revision_file.read_text(encoding="utf-8") if args.revision_file else None
        result = apply_review(args.workflow_id, args.version, args.content_hash,
                              args.decision, args.feedback, revision)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError) as exc:
        print(f"evaluation error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
