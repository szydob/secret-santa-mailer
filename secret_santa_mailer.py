#!/usr/bin/env python3
"""
Secret Santa Mailer
---------------------------------

Usage:
  - Prepare a CSV file with two columns: name,email (no header required)
  - Run: python secret_santa_mailer.py --file participants.csv --smtp smtp.example.com --from you@example.com

  Example: python secret_santa_mailer.py --file participants.csv --smtp smtp.gmail.com --from you@gmail.com

  if you use email and have 2-factor authentication enabled, you may need to create an app password (https://myaccount.google.com/security -> 2 factor authentication -> App passwords) 

  you can use --redirect-to to test sending to a single address:
    --redirect-to you@example.com

Features:
  - Generates a derangement (no one gets themselves)
  - Uses secrets.SystemRandom for strong randomness
  - Supports dry-run mode (no emails sent)
"""
import argparse
import csv
import secrets
import ssl
import sys
from email.message import EmailMessage
from getpass import getpass
from pathlib import Path
import smtplib


def read_participants(path: Path) -> list[tuple[str, str]]:
    participants: list[tuple[str, str]] = []
    with path.open("r", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row:
                continue
            name = row[0].strip()
            email = row[1].strip() if len(row) > 1 else ""
            if not name or not email:
                continue
            participants.append((name, email))
    return participants


def random_derangement(names: list[str], max_attempts: int = 10000) -> list[str]:
    rng = secrets.SystemRandom()
    n = len(names)
    if n < 2:
        raise ValueError("Need at least two participants")
    receivers = names[:]
    for _ in range(max_attempts):
        rng.shuffle(receivers)
        if all(g != r for g, r in zip(names, receivers)):
            return receivers

    # fallback: Sattolo's algorithm (produces a single cycle derangement)
    receivers = names[:]
    for i in range(n - 1, 0, -1):
        j = rng.randrange(0, i)
        receivers[i], receivers[j] = receivers[j], receivers[i]
    if all(g != r for g, r in zip(names, receivers)):
        return receivers
    raise RuntimeError("Failed to generate derangement")


def make_message(
    subject_template: str, body_template: str, giver: str, receiver: str
) -> EmailMessage:
    subject = subject_template.format(giver=giver, receiver=receiver)
    body = body_template.format(giver=giver, receiver=receiver)
    msg = EmailMessage()
    msg["Subject"] = subject
    msg.set_content(body)
    return msg


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Secret Santa mailer: generate assignments and email givers"
    )
    parser.add_argument(
        "--file", "-f", required=True, help="CSV file with name,email per line"
    )
    parser.add_argument("--smtp", required=True, help="SMTP server hostname")
    parser.add_argument(
        "--port", type=int, default=465, help="SMTP port (465 SSL, 587 TLS)"
    )
    parser.add_argument(
        "--from",
        dest="sender",
        required=False,
        help="Sender email (From). If omitted, you will be prompted.",
    )
    parser.add_argument(
        "--subject",
        default="Secret Santa — you got assigned {receiver}",
        help="Subject template",
    )
    parser.add_argument(
        "--body",
        default=(
            "Cześć {giver},\n\n"
            "Zostałeś wybrany, aby kupić prezent dla: {receiver}.\n"
            "Budżet: ~50 PLN.\n"
            "Data: 2025-12-18.\n\n"
        ),
        help="Body template",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Do not send emails, only simulate"
    )
    parser.add_argument(
        "--redirect-to",
        help="If set, route all recipient emails to this address (useful for testing)",
    )
    parser.add_argument(
        "--save-messages",
        help="Directory path to write each generated email as an .eml file instead of sending (useful for inspection)",
    )
    parser.add_argument("--save-json", help="Save mapping to JSON file")
    parser.add_argument(
        "--no-ssl", action="store_true", help="Use STARTTLS instead of SSL (port 587)"
    )
    args = parser.parse_args(argv)

    participants = read_participants(Path(args.file))
    if len(participants) < 2:
        print(
            "Need at least two valid participants (name,email) in CSV", file=sys.stderr
        )
        sys.exit(1)

    names = [p[0] for p in participants]
    emails = {p[0]: p[1] for p in participants}

    receivers = random_derangement(names)
    mapping: dict[str, str] = {
        giver: receiver for giver, receiver in zip(names, receivers)
    }

    # Ensure sender is present (prompt if omitted)
    if not args.sender:
        try:
            args.sender = input("Sender email (From): ").strip()
        except Exception:
            args.sender = None

    # Prepare SMTP password only if we will send (not dry-run) and not saving messages
    if not args.dry_run and not args.save_messages:
        password = getpass("SMTP password: ")

    sent = 0
    failures = []

    # If save_messages directory specified, ensure it exists
    save_dir = None
    if args.save_messages:
        save_dir = Path(args.save_messages)
        save_dir.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        print("Dry run — not sending. Generating messages (examples):")
        for giver, receiver in mapping.items():
            recipient_email = emails.get(giver)
            actual_recipient = args.redirect_to or recipient_email
            msg = make_message(args.subject, args.body, giver, receiver)
            msg["From"] = args.sender or "<no-sender>"
            msg["To"] = actual_recipient or "<no-recipient>"
            if save_dir:
                # write as .eml file for inspection
                fname = f"{giver.replace(' ', '_')}.eml"
                path = save_dir / fname
                with open(path, "wb") as f:
                    f.write(msg.as_bytes())
                print("Wrote:", path)
            else:
                print(f"Would send to {actual_recipient} (original: {recipient_email})")
        print("Dry run complete.")
        return

    # Connect
    context = ssl.create_default_context()
    if args.no_ssl:
        server = smtplib.SMTP(args.smtp, args.port)
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()
    else:
        server = smtplib.SMTP_SSL(args.smtp, args.port, context=context)

    try:
        server.login(args.sender, password)
    except Exception as e:
        server.quit()
        print("SMTP login failed:", e, file=sys.stderr)
        sys.exit(1)

    try:
        for giver, receiver in mapping.items():
            recipient_email = emails.get(giver)
            if not recipient_email:
                failures.append((giver, "no email"))
                continue
            actual_recipient = args.redirect_to or recipient_email
            msg = make_message(args.subject, args.body, giver, receiver)
            msg["From"] = args.sender
            msg["To"] = actual_recipient
            try:
                server.send_message(msg)
                sent += 1
                # Print where the message actually went (may be redirected)
                print("Sent to", actual_recipient, end="")
                if args.redirect_to:
                    print(f"  (original: {recipient_email})")
                else:
                    print()
            except Exception as e:
                failures.append((giver, str(e)))
    finally:
        server.quit()

    print("\nSummary:")
    print(" Sent:", sent)
    print(" Failures:", len(failures))
    if failures:
        for g, err in failures:
            print(" -", g, err)


if __name__ == "__main__":
    main()
