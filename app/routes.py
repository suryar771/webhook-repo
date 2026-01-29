from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, Response, current_app, jsonify, render_template, request
from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError

from .config import Settings
from .db import get_mongo_db
from .github import (
    extract_event,
    format_utc_iso_for_ui,
    verify_github_signature,
)


bp = Blueprint("routes", __name__)


@bp.get("/")
def index() -> str:
    return render_template("index.html")


@bp.post("/webhook")
def webhook() -> Response:
    """
    GitHub Webhook receiver.

    - Validates signature (if configured)
    - Detects event type via X-GitHub-Event
    - Normalizes and stores it in MongoDB with the required schema
    """
    settings: Settings = current_app.config["SETTINGS"]

    raw = request.get_data()  # raw bytes for signature check
    sig = request.headers.get("X-Hub-Signature-256")
    if not verify_github_signature(secret=settings.github_webhook_secret, raw_body=raw, signature_256_header=sig):
        return jsonify({"ok": False, "error": "invalid signature"}), 401

    github_event = request.headers.get("X-GitHub-Event", "")
    payload = request.get_json(silent=True) or {}
    normalized = extract_event(github_event=github_event, payload=payload)
    if normalized is None:
        return jsonify({"ok": True, "ignored": True}), 200

    db = get_mongo_db(settings)
    events = db["events"]

    doc = {
        "request_id": normalized.request_id,
        "author": normalized.author,
        "action": normalized.action,  # "PUSH" | "PULL_REQUEST" | "MERGE"
        "from_branch": normalized.from_branch,
        "to_branch": normalized.to_branch,
        "timestamp": normalized.timestamp,  # UTC ISO string
    }

    try:
        events.insert_one(doc)
    except DuplicateKeyError:
        # "No duplicate events": ignore re-deliveries and return success to GitHub.
        pass

    return jsonify({"ok": True}), 200


@bp.get("/events")
def get_events() -> Response:
    """
    Fetch latest events for the UI.
    - Sorted by timestamp descending
    - Limited
    """
    settings: Settings = current_app.config["SETTINGS"]
    db = get_mongo_db(settings)
    events = db["events"]

    limit = request.args.get("limit", default="50")
    try:
        limit_int = max(1, min(int(limit), 200))
    except ValueError:
        limit_int = 50

    cursor = (
        events.find(
            {},
            projection={
                "_id": 0,  # UI doesn't need Mongo internal ids
                "request_id": 1,
                "author": 1,
                "action": 1,
                "from_branch": 1,
                "to_branch": 1,
                "timestamp": 1,
            },
        )
        .sort("timestamp", DESCENDING)
        .limit(limit_int)
    )

    items: list[dict] = []
    for e in cursor:
        ts = str(e.get("timestamp") or "")
        e["timestamp_formatted"] = format_utc_iso_for_ui(ts) if ts else ""
        items.append(e)

    return jsonify({"events": items, "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")})

