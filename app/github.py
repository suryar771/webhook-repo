from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from datetime import datetime, timezone


def _strip_ref(ref: str | None) -> str:
    """Convert refs like 'refs/heads/main' to 'main'."""
    if not ref:
        return ""
    prefix = "refs/heads/"
    return ref[len(prefix) :] if ref.startswith(prefix) else ref


def parse_github_timestamp_to_utc_iso(value: str) -> str:
    """
    Parse a GitHub timestamp and return UTC ISO string.

    GitHub commonly uses ISO 8601 like: '2021-04-01T21:30:00Z'
    or with an offset: '2021-04-01T21:30:00+02:00'
    """
    # Handle trailing 'Z' explicitly (fromisoformat doesn't accept it on older versions)
    if value.endswith("Z"):
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        dt = datetime.fromisoformat(value)

    if dt.tzinfo is None:
        # Treat naive timestamps as UTC (defensive; GitHub should send tz-aware)
        dt = dt.replace(tzinfo=timezone.utc)

    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def ordinal(n: int) -> str:
    """Return 1 -> '1st', 2 -> '2nd', 3 -> '3rd', etc."""
    if 11 <= (n % 100) <= 13:
        return f"{n}th"
    last = n % 10
    if last == 1:
        return f"{n}st"
    if last == 2:
        return f"{n}nd"
    if last == 3:
        return f"{n}rd"
    return f"{n}th"


def format_utc_iso_for_ui(utc_iso: str) -> str:
    """
    Convert ISO UTC timestamp to UI format:
    '1st April 2021 - 9:30 PM UTC'
    """
    # Accept both 'Z' and '+00:00' forms
    dt = (
        datetime.fromisoformat(utc_iso.replace("Z", "+00:00"))
        .astimezone(timezone.utc)
    )

    day = ordinal(dt.day)
    month = dt.strftime("%B")
    year = dt.year
    hour_12 = dt.strftime("%I").lstrip("0") or "12"
    minute = dt.strftime("%M")
    am_pm = dt.strftime("%p")

    return f"{day} {month} {year} - {hour_12}:{minute} {am_pm} UTC"


def verify_github_signature(
    *,
    secret: str | None,
    raw_body: bytes,
    signature_256_header: str | None,
) -> bool:
    """
    Verify X-Hub-Signature-256 header when a secret is configured.

    If secret is not set, this returns True (useful for quick local testing).
    """
    if not secret:
        return True

    if not signature_256_header:
        return False

    if not signature_256_header.startswith("sha256="):
        return False

    sent = signature_256_header[len("sha256=") :]
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sent, expected)


@dataclass(frozen=True)
class NormalizedEvent:
    request_id: str
    author: str
    action: str  # "PUSH" | "PULL_REQUEST" | "MERGE"
    from_branch: str
    to_branch: str
    timestamp: str  # UTC ISO string


def extract_event(*, github_event: str, payload: dict) -> NormalizedEvent | None:
    """
    Normalize GitHub webhook payload to the required Mongo schema.
    Returns None when the event is not supported / cannot be normalized.
    """
    event = (github_event or "").lower()

    if event == "push":
        # request_id: commit hash
        request_id = str(payload.get("after") or "").strip()
        if not request_id:
            return None

        author = (
            (payload.get("sender") or {}).get("login")
            or ((payload.get("pusher") or {}).get("name"))
            or "unknown"
        )
        to_branch = _strip_ref(payload.get("ref"))

        # Prefer head_commit.timestamp; fall back to repository.pushed_at (epoch)
        head_commit = payload.get("head_commit") or {}
        ts = head_commit.get("timestamp")
        if isinstance(ts, str) and ts:
            timestamp = parse_github_timestamp_to_utc_iso(ts)
        else:
            # As last resort: use current time in UTC ISO (not ideal, but avoids dropping data)
            timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        return NormalizedEvent(
            request_id=request_id,
            author=str(author),
            action="PUSH",
            from_branch="",
            to_branch=str(to_branch),
            timestamp=timestamp,
        )

    if event == "pull_request":
        pr = payload.get("pull_request") or {}
        action = str(payload.get("action") or "")

        # Bonus MERGE case: PR closed AND merged=true
        if action == "closed" and bool(pr.get("merged")):
            request_id = str(pr.get("id") or "").strip()
            if not request_id:
                return None

            author = ((pr.get("merged_by") or {}) or {}).get("login") or (
                (payload.get("sender") or {}).get("login") or "unknown"
            )
            from_branch = ((pr.get("head") or {}).get("ref")) or ""
            to_branch = ((pr.get("base") or {}).get("ref")) or ""
            merged_at = pr.get("merged_at")
            if not isinstance(merged_at, str) or not merged_at:
                return None

            timestamp = parse_github_timestamp_to_utc_iso(merged_at)
            return NormalizedEvent(
                request_id=request_id,
                author=str(author),
                action="MERGE",
                from_branch=str(from_branch),
                to_branch=str(to_branch),
                timestamp=timestamp,
            )

        # Treat common PR submission/update actions as "PULL_REQUEST"
        # (opened, reopened, synchronize, ready_for_review, edited, etc.)
        request_id = str(pr.get("id") or "").strip()
        if not request_id:
            return None

        author = ((pr.get("user") or {}).get("login")) or (
            (payload.get("sender") or {}).get("login") or "unknown"
        )
        from_branch = ((pr.get("head") or {}).get("ref")) or ""
        to_branch = ((pr.get("base") or {}).get("ref")) or ""
        created_at = pr.get("created_at")
        if isinstance(created_at, str) and created_at:
            timestamp = parse_github_timestamp_to_utc_iso(created_at)
        else:
            timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        return NormalizedEvent(
            request_id=request_id,
            author=str(author),
            action="PULL_REQUEST",
            from_branch=str(from_branch),
            to_branch=str(to_branch),
            timestamp=timestamp,
        )

    return None

