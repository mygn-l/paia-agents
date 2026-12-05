"""A line in the log: the time, then what happened. It goes to the normal output, which systemd keeps."""
import time


def say(*parts):
    print(time.strftime("%H:%M:%S"), *parts, flush=True)
