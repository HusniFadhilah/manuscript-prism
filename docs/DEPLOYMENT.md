# Deployment

It is one long-running Python process with a writable data directory. It is **not** suited to serverless hosting:
audit jobs live in memory and SQLite needs a persistent disk. Use a VM or a container host with a volume.

1. Build the image (`docker build -t manuscript-prism .`) or run `./run.sh`.
2. Keep one worker. Mount `/data` on a persistent, access-restricted volume.
3. Put it behind TLS and rate limiting. The built-in password is one shared secret, not user accounts.
   The Docker image refuses to serve without `PRISM_PASSWORD`.
4. Set what you need:

| Variable | Default | Purpose |
|---|---|---|
| `PRISM_PASSWORD` | empty | Site-wide password, 12 characters or more (any user name) |
| `PRISM_REQUIRE_PASSWORD` | 0 (1 in Docker) | Refuse to serve until a password is set |
| `PRISM_DATA_DIR` | `backend/data` | Database location |
| `PRISM_ENCRYPTION_KEY` | empty | At-rest encryption. Losing it makes stored data unreadable |
| `PRISM_CONTACT_EMAIL` | empty | Polite contact for Crossref |
| `PRISM_MAX_UPLOAD_BYTES` | 25000000 | Upload limit |
| `PRISM_MAX_PAGES` / `PRISM_MAX_OCR_PAGES` | 500 / 30 | Page limits |
| `PRISM_OCR_LANG` | `eng` | Tesseract languages, e.g. `eng+ind` |
| `PRISM_MAX_REFERENCES_ONLINE` | 150 | Lookups per run |
| `PRISM_ENFORCE_PLANS` / `PRISM_PLANS_FILE` | 0 / built in | Plan limits (no billing) |
| `PRISM_STATIC_DIR` | `frontend/out` | Built web app |

Generate a key with
`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
Encryption applies to data written after it is set; do not add it to an existing database.

## Railway

Configured in the dashboard (Railway has deprecated `railway.json` for new services).

1. Put this folder in a **private** GitHub repository, with the `Dockerfile` at its root.
2. Railway: **New Project → Deploy from GitHub repo**. It detects the Dockerfile.
3. Service **Variables**: add `PRISM_PASSWORD` (12+ characters).
4. Attach a **volume** to the service, mount path `/data`.
5. **Settings → Deploy → Healthcheck Path**: `/api/health`.
6. **Settings → Networking → Generate Domain** to get an HTTPS address.

Do not set `PORT` or `RAILWAY_RUN_UID`; the image handles both. Keep one replica.
