"""The user's time zone (TIMEZONE in profile.env), which the system's times are in: the 3AM fresh start, the
scheduled tasks' times, and the times shown to the user."""
from zoneinfo import ZoneInfo

from general import env_files


def timezone():
    return ZoneInfo(env_files.profile()["TIMEZONE"])
