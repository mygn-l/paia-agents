"""The email check: each new email in the inbox is saved for the agents to read
(mail.EMAILS_LIST) and becomes a pointer in the agent's email source queue, under its Gmail thread."""
import email
import email.policy
import imaplib
import re
import time
from html.parser import HTMLParser
from pathlib import Path

from general import json_files
from general import mail

INTERVAL = 30  # seconds between checks
QUIET = 120  # seconds of quiet that finish a burst
STATE_KEYS = ("email_uid",)  # the poller state this check owns


class HtmlText(HTMLParser):
    """The visible text of an HTML email, for emails without a plain-text part."""
    def __init__(self):
        super().__init__()
        self.parts, self.hidden = [], 0

    def handle_starttag(self, tag, attrs):
        self.hidden += tag in ("script", "style")
        if tag in ("br", "p", "div", "tr", "li"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        self.hidden -= tag in ("script", "style") and self.hidden > 0

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def body_text(msg):
    """The email's text: its plain-text part, or else its HTML part's visible text."""
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    if part.get_content_type() == "text/plain":
        return part.get_content()
    parser = HtmlText()
    parser.feed(part.get_content())
    return re.sub(r"\n\s*\n+", "\n\n", "".join(parser.parts)).strip()


def save_attachments(uid, msg):
    """Save the email's attachments in its own folder. Returns their paths."""
    paths = []
    for n, part in enumerate(msg.iter_attachments(), 1):
        name = Path(part.get_filename() or "").name  # never a path out of the folder
        if name in ("", ".", ".."):
            name = f"attachment-{n}"
        folder = mail.EMAILS_LIST / str(uid)
        folder.mkdir(parents=True, exist_ok=True)
        if (folder / name).exists():  # another attachment has the same name
            name = f"{n}-{name}"
        (folder / name).write_bytes(part.get_payload(decode=True) or b"")
        paths.append(folder / name)
    return paths


def save_email(uid, msg):
    """Save one email for the agents: <uid>.txt to read, <uid>.json to reply to it."""
    mail.EMAILS_LIST.mkdir(parents=True, exist_ok=True)
    headers = [f"{h}: {msg[h]}" for h in ("From", "To", "Cc", "Date", "Subject") if msg[h]]
    attachments = save_attachments(uid, msg)
    if attachments:
        headers.append("Attachments: " + ", ".join(map(str, attachments)))
    (mail.EMAILS_LIST / f"{uid}.txt").write_text("\n".join(headers) + "\n\n" + body_text(msg))
    json_files.write(mail.EMAILS_LIST / f"{uid}.json", {
        "from": str(msg["From"] or ""), "reply_to": str(msg["Reply-To"] or ""),
        "subject": str(msg["Subject"] or ""), "message_id": str(msg["Message-ID"] or ""),
        "references": str(msg["References"] or "")})


def poll(state, agent, add):
    """New emails in the inbox, read without marking them read, one pointer each
    under its Gmail thread. First run only records where 'now' is."""
    conn = mail.imap_login()
    try:
        conn.select("INBOX", readonly=True)
        criteria = "ALL" if state.get("email_uid") is None else f"UID {state['email_uid'] + 1}:*"  # '*' always returns the last email, even if not new
        uids = [int(u) for u in conn.uid("search", None, criteria)[1][0].split()]
        last = state.get("email_uid")
        if last is None:
            state["email_uid"] = max(uids, default=0)
            return
        for uid in sorted(u for u in uids if u > last):
            meta, raw = conn.uid("fetch", str(uid), "(X-GM-THRID INTERNALDATE BODY.PEEK[])")[1][0]
            thread = re.search(rb"X-GM-THRID (\d+)", meta).group(1).decode()
            arrived = time.mktime(imaplib.Internaldate2tuple(meta))
            save_email(uid, email.message_from_bytes(raw, policy=email.policy.default))
            add(thread, {"ts": arrived, "id": str(uid)})
            state["email_uid"] = uid
    finally:
        conn.logout()
