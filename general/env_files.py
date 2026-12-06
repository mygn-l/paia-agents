"""The secrets and the user's details, from the two env files at the top of the repo: profile.env (about the user:
name, Gmail and its app password, website, city, workday's start and end, stocks, work email) and company.env (its Slack workspace's tokens, its
sites). The agents can't read either. Read when needed, never on import: a sandboxed agent's code can't read them."""
import base64
import re

from general import paths

PROFILE = paths.REPO / "profile.env"
COMPANY = paths.REPO / "company.env"
PROFILE_KEYS = ("NAME", "FULL_NAME", "EMAIL", "GMAIL_APP_PASSWORD", "RESUME_URL", "WEBSITE", "CITY", "TIMEZONE", "WORK_START", "WORK_END", "STOCKS", "SLACK_APP", "WORK_EMAIL")  # what profile.env must define
COMPANY_KEYS = ("SLACK_USER_TOKEN", "SLACK_BOT_TOKEN")  # what company.env must define


def read_env(path, keys):
    """The KEY=value lines of an env file, by name. Raises if the file is missing or doesn't define every key in `keys`."""
    values = {}
    for line in path.read_text().splitlines():
        m = re.match(r"\s*([A-Z_]+)=(.*)$", line)
        if m:
            values[m.group(1)] = m.group(2).strip()
    missing = [k for k in keys if not values.get(k)]
    if missing:
        raise KeyError(f"{path} must define: {', '.join(missing)}")
    return values


def profile():
    """The profile.env values, by name."""
    return read_env(PROFILE, PROFILE_KEYS)


def company():
    """The company.env values, by name."""
    return read_env(COMPANY, COMPANY_KEYS)


def render(text):
    """The text with every __NAME__-style placeholder filled in: the profile's values (__NAME__, __EMAIL__, ...),
    the repo's folder (__REPO__) and the home folder (__HOME__). Raises on one it doesn't know."""
    values = {**profile(), "REPO": str(paths.REPO), "HOME": str(paths.HOME)}

    def fill(match):
        if match.group(1) not in values:
            raise KeyError(f"unknown placeholder {match.group(0)}")
        return values[match.group(1)]
    return re.sub(r"__([A-Z][A-Z_]*[A-Z])__", fill, text)


def site_login(env):
    """The Authorization header that signs in to a website, from the NAME and PASSWORD of its .env."""
    values = read_env(env, ("NAME", "PASSWORD"))
    return "Basic " + base64.b64encode(f"{values['NAME']}:{values['PASSWORD']}".encode()).decode()


def secret(name):
    """A token or password, from profile.env or company.env. Raises if it's missing."""
    values = {**company(), **profile()}
    if name not in values:
        raise KeyError(f"{name} not found in {PROFILE} or {COMPANY}")
    return values[name]
