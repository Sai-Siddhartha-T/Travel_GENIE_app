import sqlite3
from contextlib import closing
from pathlib import Path

from app.schemas.travel import TravelRequest
from .flows import ProposalFlow, ReviewFlow
from .models import Decision, State
from .roles import Roles


async def advance(root: Path, *, request: dict | None = None, decision: Decision | None = None,
                  model: str | None = None) -> State:
    if (request is None) == (decision is None):
        raise ValueError("Supply one travel request or human decision")
    if request is not None:
        TravelRequest.model_validate(request)
        proposal = await ProposalFlow(Roles(model)).kickoff_async(inputs={"request": request})
        state = State.model_validate(proposal)
        directory = root / str(state.workflow_id)
        directory.mkdir(parents=True, exist_ok=False)
    else:
        directory = root / str(decision.workflow_id)
        if not (directory / "review.db").is_file():
            raise ValueError("Unknown workflow ID")

    with closing(sqlite3.connect(directory / "review.db", timeout=30)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS review (id INTEGER PRIMARY KEY, state TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS decisions (version INTEGER PRIMARY KEY, decision TEXT NOT NULL)")
        if decision:
            row = db.execute("SELECT state FROM review WHERE id=1").fetchone()
            if not row:
                raise ValueError("No saved review")
            saved = State.model_validate_json(row[0])
            decision.check(saved)
            updated = await ReviewFlow().kickoff_async(inputs={
                "review": saved.model_dump(mode="json"), "decision": decision.model_dump(mode="json")
            })
            state = State.model_validate(updated)
            db.execute("INSERT INTO decisions VALUES (?, ?)", (decision.itinerary_version, decision.model_dump_json()))
        db.execute("INSERT OR REPLACE INTO review VALUES (1, ?)", (state.model_dump_json(),))
    return state

