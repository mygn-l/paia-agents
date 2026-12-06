"""The Gmail inbox the agents read and send from, and where its emails are saved for them."""
from general import paths
from general import env_files

AGENT_HEADER = "X-Agent"  # on every email the agents send
IMAP_HOST = "imap.gmail.com"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
TIMEOUT = 15
EMAILS_LIST = paths.STATE / "emails"  # each email to the inbox, as <id>.txt (what the agents read), <id>.json (for replies) and <id>/ (its attachments)


def me():
    """The inbox's address. Read when needed, not on import: the agents' sandbox can't read profile.env."""
    return env_files.profile()["EMAIL"]


def app_password():
    """The inbox's app password."""
    return env_files.profile()["GMAIL_APP_PASSWORD"]


def imap_login():
    """A logged-in IMAP connection to the inbox."""
    import imaplib
    conn = imaplib.IMAP4_SSL(IMAP_HOST, timeout=TIMEOUT)
    conn.login(me(), app_password())
    return conn


def send_email(msg):
    """Send an email (an email.message.EmailMessage) from the inbox."""
    import smtplib
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=TIMEOUT) as smtp:
        smtp.login(me(), app_password())
        smtp.send_message(msg)
