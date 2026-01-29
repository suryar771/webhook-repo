import requests
import json
import time
from datetime import datetime, timezone

BASE_URL = "http://localhost:5001"
WEBHOOK_URL = f"{BASE_URL}/webhook"
EVENTS_URL = f"{BASE_URL}/events"

def log(msg):
    print(f"[TEST] {msg}")

def check_health():
    try:
        r = requests.get(BASE_URL)
        return r.status_code == 200
    except:
        return False

def verify_push():
    log("Verifying PUSH event...")
    payload = {
        "ref": "refs/heads/main",
        "after": "1234567890abcdef",
        "repository": {"name": "action-repo"},
        "pusher": {"name": "test-user"},
        "head_commit": {"timestamp": datetime.now(timezone.utc).isoformat()}
    }
    headers = {
        "X-GitHub-Event": "push",
        "Content-Type": "application/json"
    }
    r = requests.post(WEBHOOK_URL, json=payload, headers=headers)
    log(f"Response: {r.status_code} {r.text}")
    assert r.status_code == 200, f"Push failed: {r.text}"
    log("Push event sent successfully.")

def verify_pr():
    log("Verifying PULL_REQUEST event...")
    payload = {
        "action": "opened",
        "pull_request": {
            "id": 999,
            "user": {"login": "pr-author"},
            "head": {"ref": "feature-branch"},
            "base": {"ref": "main"},
            "created_at": datetime.now(timezone.utc).isoformat()
        }
    }
    headers = {
        "X-GitHub-Event": "pull_request",
        "Content-Type": "application/json"
    }
    r = requests.post(WEBHOOK_URL, json=payload, headers=headers)
    assert r.status_code == 200, f"PR failed: {r.text}"
    log("PR event sent successfully.")

def verify_merge():
    log("Verifying MERGE event...")
    payload = {
        "action": "closed",
        "pull_request": {
            "id": 1000,
            "merged": True,
            "merged_by": {"login": "merge-master"},
            "head": {"ref": "feature-branch-2"},
            "base": {"ref": "main"},
            "merged_at": datetime.now(timezone.utc).isoformat()
        }
    }
    headers = {
        "X-GitHub-Event": "pull_request",
        "Content-Type": "application/json"
    }
    r = requests.post(WEBHOOK_URL, json=payload, headers=headers)
    assert r.status_code == 200, f"Merge failed: {r.text}"
    log("Merge event sent successfully.")

def check_events_via_api():
    log("Checking GET /events...")
    r = requests.get(EVENTS_URL)
    assert r.status_code == 200, "Failed to get events"
    data = r.json()
    events = data.get("events", [])
    
    # We expect at least the 3 events we just sent
    # We can check for specific authors or actions
    
    found_push = any(e['action'] == "PUSH" and e['author'] == "test-user" for e in events)
    found_pr = any(e['action'] == "PULL_REQUEST" and e['author'] == "pr-author" for e in events)
    found_merge = any(e['action'] == "MERGE" and e['author'] == "merge-master" for e in events)

    if found_push and found_pr and found_merge:
        log("SUCCESS: All events found in API.")
    else:
        log("FAILURE: Missing events in API.")
        log(f"Events found: {json.dumps(events[:5], indent=2)}")
        exit(1)

if __name__ == "__main__":
    log("Waiting for server...")
    retries = 5
    while retries > 0:
        if check_health():
            break
        time.sleep(1)
        retries -= 1
    
    if retries == 0:
        log("Server not up. Exiting.")
        exit(1)

    try:
        verify_push()
        time.sleep(1)
        verify_pr()
        time.sleep(1)
        verify_merge()
        time.sleep(2) # Wait for potential async writes if any (though Mongo insert is usually fast enough)
        check_events_via_api()
    except Exception as e:
        log(f"Test failed with exception: {e}")
        exit(1)
