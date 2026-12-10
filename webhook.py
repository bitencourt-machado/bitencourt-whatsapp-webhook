#!/usr/bin/env python3
"""Webhook receiver for WhatsApp Cloud API (Bitencourt Machado Advocacia).

Meta calls:
  GET  /webhook?hub.mode=subscribe&hub.verify_token=<TOKEN>&hub.challenge=<CHALLENGE>
       -> returns the challenge verbatim when the token matches.
  POST /webhook  (JSON body from Meta)
       -> stores incoming messages and delivery statuses, returns 200 fast.

Storage (append-only, local):
  ~/workspace/custom-connectors/custom.whatsapp-cloud/inbox/messages.jsonl
  one JSON object per line: received_at, from, wa_id, name, type, text, message_id, raw

Read-back (so Muse can poll a hosted copy):
  GET /inbox?token=<READ_TOKEN>&since=<ISO timestamp, optional>
      -> JSON {"messages": [...]} of stored records with received_at > since.
      Requires READ_TOKEN env var; without it, 403.

Run:
  VERIFY_TOKEN=<token> READ_TOKEN=<token> python3 webhook.py [port, default 8080]
  Port also honoured from the PORT env var (hosting platforms set it).
  Binds 0.0.0.0 when PORT is set (hosted), otherwise 127.0.0.1 (local test).

No secrets are stored in this file. The verify token comes from the
VERIFY_TOKEN environment variable. Do not log message bodies to stdout
beyond a one-line summary (from + type).
"""
import json
import os
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path.home() / "workspace/custom-connectors/custom.whatsapp-cloud"
INBOX = BASE / "inbox"
INBOX_FILE = INBOX / "messages.jsonl"
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "")
READ_TOKEN = os.environ.get("READ_TOKEN", "")


def append_record(record):
    INBOX.mkdir(parents=True, exist_ok=True)
    with open(INBOX_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # keep logs quiet
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, code, body, ctype="text/plain"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.rstrip("/") == "/health":
            return self._send(200, "OK")
        if parsed.path.rstrip("/") == "/inbox":
            qs = parse_qs(parsed.query)
            if not READ_TOKEN or qs.get("token", [""])[0] != READ_TOKEN:
                return self._send(403, "forbidden")
            since = qs.get("since", [""])[0]
            records = []
            if INBOX_FILE.exists():
                for line in open(INBOX_FILE, encoding="utf-8"):
                    try:
                        rec = json.loads(line)
                    except Exception:
                        continue
                    if not since or rec.get("received_at", "") > since:
                        records.append(rec)
            return self._send(200, json.dumps({"messages": records}, ensure_ascii=False), "application/json")
        if parsed.path.rstrip("/") != "/webhook":
            return self._send(404, "not found")
        qs = parse_qs(parsed.query)
        mode = qs.get("hub.mode", [""])[0]
        token = qs.get("hub.verify_token", [""])[0]
        challenge = qs.get("hub.challenge", [""])[0]
        if mode == "subscribe" and VERIFY_TOKEN and token == VERIFY_TOKEN and challenge:
            return self._send(200, challenge)
        return self._send(403, "verification failed")

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path.rstrip("/") != "/webhook":
            return self._send(404, "not found")
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            return self._send(400, "bad json")
        now = datetime.now(timezone.utc).isoformat()
        try:
            for entry in payload.get("entry", []):
                for change in entry.get("changes", []):
                    value = change.get("value", {})
                    contacts = {c.get("wa_id"): c for c in value.get("contacts", [])}
                    for msg in value.get("messages", []):
                        contact = contacts.get(msg.get("from"), {})
                        record = {
                            "received_at": now,
                            "from": msg.get("from"),
                            "wa_id": msg.get("from"),
                            "name": contact.get("profile", {}).get("name"),
                            "type": msg.get("type"),
                            "text": (msg.get("text") or {}).get("body")
                            if msg.get("type") == "text" else None,
                            "message_id": msg.get("id"),
                            "timestamp": msg.get("timestamp"),
                            "raw": msg,
                        }
                        append_record(record)
                        print(f"message from {record['from']} type={record['type']}", flush=True)
                    for st in value.get("statuses", []):
                        append_record({
                            "received_at": now, "status": st.get("status"),
                            "message_id": st.get("id"), "recipient": st.get("recipient_id"),
                            "raw": st,
                        })
        except Exception as e:  # never fail Meta's delivery because of our storage
            print(f"webhook store error: {e}", file=sys.stderr, flush=True)
        return self._send(200, "OK")


if __name__ == "__main__":
    if not VERIFY_TOKEN:
        print("VERIFY_TOKEN env var is required", file=sys.stderr)
        sys.exit(2)
    port = int(os.environ.get("PORT") or (sys.argv[1] if len(sys.argv) > 1 else 8080))
    host = "0.0.0.0" if "PORT" in os.environ else "127.0.0.1"
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"webhook listening on {host}:{port} /webhook", flush=True)
    server.serve_forever()
