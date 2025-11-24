# Secret Santa Mailer

a lightweight Python tool to generate Secret Santa pairings and send personalized emails.

Quick start

- (optional) Activate the virtualenv:

```bash
source .venv/bin/activate
```

- Dry-run (simulate only):

```bash
python "./secret_santa_mailer.py" --file "./participants.csv" --smtp smtp.example.com --from you@example.com --dry-run
```

Testing: receive all messages yourself

- To route every generated message to a single address for inspection, use `--redirect-to`:

```bash
python "./secret_santa_mailer.py" --file "./participants.csv" --smtp smtp.example.com --from you@example.com --redirect-to you@example.com
```

Note: `--redirect-to` reveals the full giver→receiver mapping to the recipient.

Save messages locally (inspect .eml files)

```bash
python "./secret_santa_mailer.py" --file "./participants.csv" --smtp smtp.example.com --from you@example.com --dry-run --save-messages "./messages"
```

Gmail notes

- Use `smtp.gmail.com` and `--port 465` (SSL) or `--port 587 --no-ssl` (STARTTLS).
- If your Google account has 2‑step verification enabled, generate an App Password (16 chars) and use it as the SMTP password.

Security

- `--redirect-to` is for testing only — it exposes mapping information.
- Ensure participant names are unique in `participants.csv` (or use emails as identifiers) to avoid key collisions.

Files

- `secret_santa_mailer.py` — main script
- `participants.csv` — name,email lines
