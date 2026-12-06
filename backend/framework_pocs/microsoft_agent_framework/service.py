import json
import logging
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4

from agent_framework import FileCheckpointStorage
from app.schemas.travel import TravelRequest
from .models import Decision, State
from .workflow import travel_review


async def advance(root: Path, *, request: dict | None = None, decision: Decision | None = None) -> State:
    """Publish the next review or terminal state once, even across competing CLI processes."""
    if (request is None) == (decision is None):
        raise ValueError("Supply either a travel request or a review decision")
    if request is not None:
        TravelRequest.model_validate(request)
    workflow_id: UUID = decision.workflow_id if decision else uuid4()
    directory = root / str(workflow_id)
    if decision and not directory.is_dir():
        raise ValueError("Unknown workflow ID")
    directory.mkdir(parents=True, exist_ok=True)
    storage = FileCheckpointStorage(directory / "checkpoints")
    flow = travel_review.build(checkpoint_storage=storage)
    with closing(sqlite3.connect(directory / "review.db", timeout=30)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS review (id INTEGER PRIMARY KEY, state TEXT, checkpoint TEXT)")
        db.execute("BEGIN IMMEDIATE")
        if decision:
            row = db.execute("SELECT state, checkpoint FROM review WHERE id=1").fetchone()
            if row is None:
                raise ValueError("No saved review")
            decision.check(State.model_validate_json(row[0]))
            db.execute("CREATE TABLE IF NOT EXISTS decisions (version INTEGER PRIMARY KEY, decision TEXT NOT NULL)")
            db.execute("INSERT INTO decisions VALUES (?, ?)", (decision.itinerary_version, decision.model_dump_json()))
            # Functional workflows replay from the start. Include prior human responses
            # so earlier review points resolve to their original decisions.
            responses = {f"review-{version}": json.loads(raw) for version, raw in
                         db.execute("SELECT version, decision FROM decisions ORDER BY version")}
            result = await flow.run(checkpoint_id=row[1], responses=responses)
        else:
            result = await flow.run({"workflow_id": str(workflow_id), "travel_request": request})
        pending = result.get_request_info_events()
        outputs = result.get_outputs()
        if not pending and not outputs:
            raise RuntimeError(f"Workflow stopped without a review or itinerary: {result.get_final_state()}")
        state = State.model_validate(pending[0].data if pending else outputs[0])
        checkpoint = await storage.get_latest(workflow_name="travel_review")
        if pending and checkpoint is None:
            raise RuntimeError("Missing review checkpoint")
        db.execute("INSERT OR REPLACE INTO review VALUES (1, ?, ?)",
                   (state.model_dump_json(), checkpoint.checkpoint_id if checkpoint else None))
    logging.getLogger(__name__).info(json.dumps({"workflow_id": str(workflow_id),
        "version": state.itinerary_version, "status": state.workflow_status}))
    return state


