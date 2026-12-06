"""Send a reply to one of the user's emails from his Gmail, in the email's thread,
to its sender (its Reply-To if it has one), signed "Best," and his full name. Only once the user has approved the exact reply.
Gmail keeps it in his Sent folder. A tool of the MCP server.
"""
import email.message
import email.utils

from general import env_files
from general import json_files
from general import mail


def send_reply(args):
    email_id, reply = str(args["email_id"]), args["reply"]
    if not email_id.isdigit():  # an email's id is its number in the inbox: never a path
        raise ValueError(f"not an email id: {email_id}")
    original = json_files.read(mail.EMAILS_LIST / f"{email_id}.json", None)
    if original is None:
        raise FileNotFoundError(f"no email {email_id} in {mail.EMAILS_LIST}")

    msg = email.message.EmailMessage()
    msg["From"] = mail.me()
    msg["To"] = original["reply_to"] or original["from"]
    subject = original["subject"]
    msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
    if original["message_id"]:  # keeps the reply in the email's thread
        msg["In-Reply-To"] = original["message_id"]
        msg["References"] = f"{original['references']} {original['message_id']}".strip()
    msg["Date"] = email.utils.formatdate(localtime=True)
    msg["Message-ID"] = email.utils.make_msgid()
    msg[mail.AGENT_HEADER] = "reply"
    msg.set_content(f"{reply.rstrip()}\n\nBest,\n{env_files.profile()['FULL_NAME']}\n")

    mail.send_email(msg)
    return f"reply sent to {msg['To']}"


TOOLS = [{"name": "send_reply", "run": send_reply,
          "description": "Reply to one of the user's emails from his Gmail, in its thread, to its sender. Only once he has approved the exact reply, "
                         "sent to him on Slack. Write the greeting and the content, like \"Hi <name>,\" then the message: it's signed \"Best,\" and his full name.",
          "inputSchema": {"type": "object", "required": ["email_id", "reply"], "properties": {
              "email_id": {"type": "string", "description": "the email's id, as in its saved file's name"},
              "reply": {"type": "string"}}}}]
