"""Operator command for workflow and HITL outbox reconciliation."""

import argparse
import asyncio
import json
import sys
from uuid import UUID

from app.db.engine import async_engine, sync_engine
from app.workflows.runtime import WorkflowRuntime


async def _reconcile(
    workflow_id: UUID | None, retry_errors: bool, dry_run: bool
) -> dict:
    runtime = WorkflowRuntime()
    await runtime.start()
    try:
        return await runtime.reconcile_workflows(
            workflow_id, retry_errors=retry_errors, dry_run=dry_run
        )
    finally:
        try:
            await runtime.stop()
        finally:
            try:
                await async_engine.dispose()
            finally:
                sync_engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reconcile pending Travel-Genie workflow and HITL state."
    )
    parser.add_argument(
        "--workflow-id",
        type=UUID,
        help="Limit reconciliation to a single workflow UUID.",
    )
    parser.add_argument(
        "--retry-errors",
        action="store_true",
        help=(
            "Retry error-state decisions/workflows only when their checkpoints "
            "are available; missing checkpoints remain in error."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report pending and errored state without executing any recovery.",
    )
    args = parser.parse_args()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    report = asyncio.run(
        _reconcile(args.workflow_id, args.retry_errors, args.dry_run)
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
