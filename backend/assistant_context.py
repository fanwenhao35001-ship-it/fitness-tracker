"""Conversation-scoped references for assistant actions.

Temporary entities are deliberately resolved through an exact chat session.
Formal application data may be queried elsewhere, but action drafts from another
chat are never eligible as the referent of words such as "这个".
"""

from __future__ import annotations

import json
from typing import Any

from sqlmodel import Session, select

from .models import AssistantActionDraft, AssistantActionGroup


REFERENCE_ACTION_TYPES = {"create_food_item", "create_meal_log"}


def latest_session_action_candidate(
    session: Session,
    *,
    profile_id: int | None,
    session_id: int | None,
) -> dict[str, Any] | None:
    """Return the newest structured food/meal candidate in this chat only."""
    if not session_id:
        return None
    groups = session.exec(
        select(AssistantActionGroup)
        .where(
            AssistantActionGroup.session_id == session_id,
            AssistantActionGroup.profile_id == profile_id,
            AssistantActionGroup.planner_mode == "structured",
        )
        .order_by(AssistantActionGroup.created_at.desc())
    ).all()
    for group in groups:
        rows = session.exec(
            select(AssistantActionDraft)
            .where(AssistantActionDraft.group_id == group.id)
            .order_by(AssistantActionDraft.sequence.desc())
        ).all()
        for row in rows:
            if row.status in {"cancelled", "expired", "failed"}:
                continue
            try:
                action_meta = (json.loads(row.actions_json or "[]") or [{}])[0]
                action_type = str(action_meta.get("action_type") or row.tool_name)
                payload = json.loads(row.payload_json or "{}")
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
            if action_type not in REFERENCE_ACTION_TYPES or not isinstance(payload, dict):
                continue
            return {
                "action_type": action_type,
                "payload": payload,
                "action_id": row.id,
                "group_id": group.id,
                "turn_id": group.turn_id,
                "session_id": group.session_id,
            }
    return None
