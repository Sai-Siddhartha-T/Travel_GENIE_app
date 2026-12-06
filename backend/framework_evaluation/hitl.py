from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from uuid import UUID, uuid4

from .models import HumanDecision, ModelProposal


def content_hash(proposal: ModelProposal) -> str:
    canonical = json.dumps(proposal.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class ReviewLedger:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS reviews (
                    workflow_id TEXT PRIMARY KEY,
                    itinerary_version INTEGER NOT NULL,
                    content_hash TEXT NOT NULL,
                    proposal_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    final_json TEXT
                )"""
            )
            db.execute(
                """CREATE TABLE IF NOT EXISTS decisions (
                    workflow_id TEXT NOT NULL,
                    itinerary_version INTEGER NOT NULL,
                    decision_json TEXT NOT NULL,
                    PRIMARY KEY (workflow_id, itinerary_version)
                )"""
            )

    def persist_pending(self, proposal: ModelProposal,
                        workflow_id: UUID | None = None) -> dict[str, object]:
        workflow = workflow_id or uuid4()
        payload = proposal.model_dump_json()
        digest = content_hash(proposal)
        with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
            db.execute(
                "INSERT INTO reviews VALUES (?, 1, ?, ?, 'awaiting_review', NULL)",
                (str(workflow), digest, payload),
            )
        return {
            "workflow_id": str(workflow),
            "itinerary_version": 1,
            "content_hash": digest,
            "proposal": proposal.model_dump(mode="json"),
            "status": "awaiting_review",
        }

    def get(self, workflow_id: UUID) -> dict[str, object]:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                """SELECT itinerary_version, content_hash, proposal_json, status, final_json
                   FROM reviews WHERE workflow_id = ?""",
                (str(workflow_id),),
            ).fetchone()
        if row is None:
            raise ValueError("Unknown workflow ID")
        return {
            "workflow_id": str(workflow_id),
            "itinerary_version": row[0],
            "content_hash": row[1],
            "proposal": ModelProposal.model_validate_json(row[2]).model_dump(mode="json"),
            "status": row[3],
            "final_itinerary": json.loads(row[4]) if row[4] else None,
        }

    def apply(self, decision: HumanDecision) -> dict[str, object]:
        with closing(sqlite3.connect(self.path, timeout=30, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute(
                    """SELECT itinerary_version, content_hash, proposal_json, status
                       FROM reviews WHERE workflow_id = ?""",
                    (str(decision.workflow_id),),
                ).fetchone()
                if row is None:
                    raise ValueError("Unknown workflow ID")
                version, saved_hash, proposal_json, status = row
                current = ModelProposal.model_validate_json(proposal_json)
                if content_hash(current) != saved_hash:
                    raise ValueError("Persisted proposal content hash mismatch")
                if status != "awaiting_review":
                    raise ValueError("Review is no longer pending")
                if (decision.itinerary_version != version or decision.content_hash != saved_hash):
                    raise ValueError("Decision does not match the pending workflow version and content")

                db.execute(
                    "INSERT INTO decisions VALUES (?, ?, ?)",
                    (str(decision.workflow_id), version, decision.model_dump_json()),
                )
                if decision.decision == "modify":
                    revised = decision.revision
                    if revised is None or revised == current:
                        raise ValueError("Modification must change the proposal")
                    next_version = version + 1
                    revised_json = revised.model_dump_json()
                    revised_hash = content_hash(revised)
                    db.execute(
                        """UPDATE reviews SET itinerary_version = ?, content_hash = ?,
                           proposal_json = ?, status = 'awaiting_review'
                           WHERE workflow_id = ?""",
                        (next_version, revised_hash, revised_json, str(decision.workflow_id)),
                    )
                elif decision.decision == "approve":
                    db.execute(
                        """UPDATE reviews SET status = 'approved', final_json = ?
                           WHERE workflow_id = ?""",
                        (proposal_json, str(decision.workflow_id)),
                    )
                else:
                    db.execute(
                        "UPDATE reviews SET status = 'rejected' WHERE workflow_id = ?",
                        (str(decision.workflow_id),),
                    )
                db.commit()
            except Exception:
                db.rollback()
                raise
        return self.get(decision.workflow_id)
