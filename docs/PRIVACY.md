# Privacy and security

This describes what the software does. It is not a legal privacy policy or a compliance statement.

## Storage

- Documents (parsed text and the original file) and audit results are stored in SQLite in `PRISM_DATA_DIR`.
- A workspace is a random key kept in the browser's local storage. The server stores only its SHA-256 hash and
  scopes every query to it. Anyone who has the key has the workspace; losing it loses access. There are no accounts.
- `PRISM_ENCRYPTION_KEY` (a Fernet key) encrypts file names, document content, results and review notes. It is off
  by default. Metadata (ids, dates, format, finding fingerprints) and the lookup cache are not encrypted.
- Retention defaults to 30 days, can be changed per workspace (0 keeps data), and is enforced when the API is used.
  Documents or the whole workspace can be deleted in the app. Backups are the operator's responsibility.

## What leaves the server

Nothing, unless the user ticks the online reference check. Then DOIs and reference-list strings (title, author,
year and so on) go to api.crossref.org, doi.org and api.datacite.org. Manuscript body text is not sent. Responses
are cached under a hashed key for 7 days. If `PRISM_CONTACT_EMAIL` is set it is sent in the User-Agent.
No AI service is called and nothing is used for training.

## Safeguards

File type, size, page and archive-expansion limits; ZIP members are read, not extracted to disk, and uploaded
code is never executed; spreadsheet formula injection is neutralised in CSV and XLSX exports; parsing errors are
logged by exception type only. Web server access logs contain request paths with random ids, not content.

## Before exposing it to others

Not done here: authentication, TLS, rate limiting, malware scanning, parser sandboxing, security audit,
penetration test. Add them before hosting manuscripts for other people.
