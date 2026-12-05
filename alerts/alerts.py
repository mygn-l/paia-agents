"""The alert service: every other service's error output goes to one file (StandardError in each service), and
this sends the user whatever is written to that file, one Slack message per batch of new lines (a crash
report is many lines). If Slack can't be reached, the same text is tried again, so nothing is lost."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import log  # noqa: E402
import slack  # noqa: E402

ERRORS = Path(sys.argv[1]) if len(sys.argv) > 1 else paths.STATE / "agent-errors.log"
CHECK_EVERY = 2  # seconds
SEND_RETRY = 30  # seconds between tries while Slack can't be reached
MAX_MESSAGE = 3500  # characters; Slack cuts longer messages

ERRORS.touch()
read_to = ERRORS.stat().st_size  # only errors written from now on
while True:
    size = ERRORS.stat().st_size
    if size < read_to:  # the file was emptied or replaced: start from its beginning
        read_to = 0
    if size > read_to:
        with open(ERRORS, "rb") as f:
            f.seek(read_to)
            new = f.read(size - read_to).decode("utf-8", "replace").strip()
        while True:
            try:
                slack.send_to_me(f"error in the agents:\n```\n{new[:MAX_MESSAGE]}\n```")
                break
            except Exception as e:  # Slack can't be reached: the same text is tried again
                log.say("alert not sent yet, trying again in", SEND_RETRY, "seconds:", f"{type(e).__name__}: {e}")
                time.sleep(SEND_RETRY)
        read_to = size
    time.sleep(CHECK_EVERY)
