"""Firestore helper for persisting garment ranking history.

Requires GOOGLE_APPLICATION_CREDENTIALS env pointing to a service-account JSON key.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

_db = None

COLLECTION = "ranking_history"


def _get_db():
    """Lazily initialise the Firestore client."""
    global _db
    if _db is not None:
        return _db

    from google.cloud import firestore

    _db = firestore.Client()
    return _db


def save_ranking(
    user_id: str,
    ranked_options: List[dict],
    context: Optional[str] = None,
) -> str:
    """Write a garment ranking result to Firestore. Returns the doc ID."""
    db = _get_db()

    doc_data = {
        "user_id": user_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "ranked_garments": [
            {
                "label": opt.get("label", ""),
                "description": opt.get("description", ""),
                "confidence": opt.get("confidence", 0),
            }
            for opt in ranked_options
        ],
        "context": context,
    }

    _, doc_ref = db.collection(COLLECTION).add(doc_data)
    print(f"✅ Firestore: saved ranking {doc_ref.id} for user {user_id}")
    return doc_ref.id


def get_ranking_history(user_id: str, limit: int = 20) -> List[dict]:
    """Fetch recent ranking history for a user from Firestore."""
    db = _get_db()

    docs = (
        db.collection(COLLECTION)
        .where("user_id", "==", user_id)
        .order_by("timestamp", direction="DESCENDING")
        .limit(limit)
        .stream()
    )
    return [{"id": doc.id, **doc.to_dict()} for doc in docs]
