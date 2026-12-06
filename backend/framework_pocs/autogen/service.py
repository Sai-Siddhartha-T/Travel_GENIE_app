import json
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from autogen_agentchat.messages import TextMessage
from app.schemas.travel import TravelRequest
from .models import Decision, State
from .team import build_team, revision


async def advance(root: Path, *, request: dict | None = None, decision: Decision | None = None) -> State:
    if (request is None) == (decision is None):
        raise ValueError("Supply one request or decision")
    team = build_team()
    if request is not None:
        TravelRequest.model_validate(request)
        workflow_id = str(uuid4())
        message = TextMessage(source="application", content=json.dumps({
            "workflow_id": workflow_id, "travel_request": request}))
        directory = root / workflow_id
        directory.mkdir(parents=True)
    else:
        directory = root / str(decision.workflow_id)
        if not (directory / "review.db").is_file():
            raise ValueError("Unknown workflow ID")
        message = TextMessage(source="human", content=decision.model_dump_json())

    with closing(sqlite3.connect(directory / "review.db", timeout=30)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS review (id INTEGER PRIMARY KEY, state TEXT, team TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS decisions (version INTEGER PRIMARY KEY, decision TEXT)")
        if decision:
            row = db.execute("SELECT state, team FROM review WHERE id=1").fetchone()
            if row is None:
                raise ValueError("No saved review")
            saved = State.model_validate_json(row[0])
            decision.check(saved)
            if decision.decision == "modify":
                revision(saved, decision.feedback)
            await team.load_state(json.loads(row[1]))
        result = await team.run(task=message)
        last = result.messages[-1]
        if last.source != "planner":
            raise RuntimeError(f"Team stopped before the planner: {result.stop_reason}")
        state = State.model_validate_json(last.to_text())
        snapshot = json.dumps(await team.save_state())
        db.execute("INSERT OR REPLACE INTO review VALUES (1, ?, ?)", (state.model_dump_json(), snapshot))
        if decision:
            db.execute("INSERT INTO decisions VALUES (?, ?)", (decision.itinerary_version, decision.model_dump_json()))
    return state

