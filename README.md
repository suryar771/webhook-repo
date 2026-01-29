## webhook-repo (Flask + MongoDB GitHub Webhook Receiver)

This service receives GitHub Webhooks at `POST /webhook`, stores normalized events in MongoDB, and renders a minimal UI that polls `GET /events` every **15 seconds**.

### Supported events
- **PUSH** (`X-GitHub-Event: push`)
- **PULL_REQUEST** (`X-GitHub-Event: pull_request`)
- **MERGE** (bonus): `pull_request` where `action=closed` and `pull_request.merged=true`

### MongoDB schema (exact)
Each event is stored in the `events` collection using:

```js
{
  _id: ObjectId (Mongo default),
  request_id: string,      // commit hash for PUSH, PR ID for PR/MERGE
  author: string,          // GitHub username
  action: string,          // Enum: "PUSH", "PULL_REQUEST", "MERGE"
  from_branch: string,     // source branch (empty for push)
  to_branch: string,       // destination branch
  timestamp: string        // UTC datetime string (ISO format)
}
```

Notes:
- `timestamp` is always stored in **UTC** and serialized to ISO format (e.g. `2021-04-01T21:30:00Z`).
- A unique index on `(request_id, action)` prevents duplicates from GitHub redeliveries.

---

## Run locally

### 1) Start MongoDB
If you already have MongoDB running locally on `mongodb://localhost:27017`, you can skip this.

### 2) Create a virtualenv and install deps

```bash
cd webhook-repo
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3) Configure environment variables
Create an `.env` (optional) or export env vars:

- `MONGO_URI` (default: `mongodb://localhost:27017`)
- `MONGO_DB_NAME` (default: `github_events`)
- `GITHUB_WEBHOOK_SECRET` (optional but recommended)

Example:

```bash
export MONGO_URI="mongodb://localhost:27017"
export MONGO_DB_NAME="github_events"
export GITHUB_WEBHOOK_SECRET="your-webhook-secret"
```

### 4) Run the Flask app

```bash
python run.py
```

Open:
- UI: `http://localhost:5001/`
- Events API: `http://localhost:5001/events`

---

## How the webhook works (high-level)
1. GitHub sends a POST request to `/webhook`.
2. The app validates the signature (`X-Hub-Signature-256`) **if** `GITHUB_WEBHOOK_SECRET` is set.
3. The app detects the event type using `X-GitHub-Event`.
4. The payload is normalized into the required schema and written to MongoDB.
5. The UI polls `GET /events` every 15 seconds and renders clean human-readable messages.

---

## Test locally with ngrok

### 1) Start ngrok

```bash
ngrok http 5001
```

Copy the HTTPS forwarding URL, e.g.:
`https://<your-subdomain>.ngrok-free.app`

### 2) Configure webhook in `action-repo`
In your GitHub repo `action-repo`:
- **Payload URL**: `https://<your-subdomain>.ngrok-free.app/webhook`
- **Content type**: `application/json`
- **Secret**: must match `GITHUB_WEBHOOK_SECRET`
- Enable events:
  - Pushes
  - Pull requests

### 3) Trigger events
- Push a commit
- Open a pull request
- Merge the PR (bonus merge event)

Then refresh `http://localhost:5001/` to see the rendered log (it also auto-refreshes).

