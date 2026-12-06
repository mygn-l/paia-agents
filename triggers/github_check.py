"""The GitHub check: new activity on the user's open PRs (reviews, comments, failed
checks, a merge conflict, ready to merge) and new review requests become pointers in the agent's GitHub source
queue, under the PR."""
import calendar
import copy
import json
import re
import subprocess
import time


INTERVAL = 60  # seconds between checks
QUIET = 120  # seconds of quiet that finish a burst
STATE_KEYS = ("github", "github_started")  # the poller state this check owns
RETRIES = 2  # extra tries after a GitHub server error
RETRY_WAIT = 10  # seconds between them
TIMEOUT = 60
READY = ("CLEAN", "HAS_HOOKS")  # merge states that mean ready to merge
FAILED = ("FAILURE", "ERROR")  # check results that mean failed
CONFLICT = "DIRTY"
UNKNOWN = "UNKNOWN"  # GitHub is still working the merge state out
LIMIT = "100"


def gh(*args):
    """Run the GitHub CLI and return its JSON. GitHub's own server errors (HTTP 5xx) are
    retried a few times, since they usually clear. Raises with GitHub's reason if it fails."""
    for attempt in range(RETRIES + 1):
        r = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=TIMEOUT)
        if r.returncode == 0:
            return json.loads(r.stdout) if r.stdout.strip() else None
        reason = r.stderr.strip() or r.stdout.strip()
        if not re.search(r"HTTP 5\d\d", reason) or attempt == RETRIES:
            raise RuntimeError(f"gh {' '.join(args)}: {reason}")
        time.sleep(RETRY_WAIT)


def gh_time(iso):
    """'2026-11-24T19:15:47Z' -> seconds. Raises on a missing or malformed time."""
    return float(calendar.timegm(time.strptime(iso, "%Y-%m-%dT%H:%M:%SZ")))


_memory = {"me": None}


def gh_me():
    """The GitHub login the system runs as: whoever `gh` is logged in as. It never changes, so it's looked up once."""
    if _memory["me"] is None:
        _memory["me"] = gh("api", "user")["login"]
    return _memory["me"]


def by_someone_else(user):
    """Someone other than the user, and not a bot."""
    login = (user or {}).get("login", "")
    is_bot = (user or {}).get("type") == "Bot" or login.endswith("[bot]")
    return bool(login) and login != gh_me() and not is_bot


def poll_pr(url, repo, seen, record_only):
    """New activity on one of the user's open PRs, as pointers. `seen` is this PR's
    record of what was already found, updated only once all of it is found, so a check that fails partway loses nothing."""
    num = url.rstrip("/").split("/")[-1]
    found, done = [], seen
    seen = copy.deepcopy(done)

    for r in gh("api", f"repos/{repo}/pulls/{num}/reviews?per_page=100") or []:  # 1. reviews
        if r["id"] in seen["reviews"] or r.get("state") == "PENDING":
            continue
        seen["reviews"].append(r["id"])
        if by_someone_else(r.get("user")):
            found.append({"ts": gh_time(r["submitted_at"]), "kind": "review", "link": r["html_url"]})

    for c in gh("api", f"repos/{repo}/issues/{num}/comments?per_page=100") or []:  # 2. comments
        if c["id"] in seen["comments"]:
            continue
        seen["comments"].append(c["id"])
        if by_someone_else(c.get("user")):
            found.append({"ts": gh_time(c["created_at"]), "kind": "comment", "link": c["html_url"]})

    info = gh("pr", "view", url, "--json", "headRefOid,mergeStateStatus,statusCheckRollup")
    sha = info["headRefOid"]
    for c in info.get("statusCheckRollup") or []:  # 4. failed checks
        result = c.get("conclusion") or c.get("state")
        key = f"{sha}:{c.get('name') or c.get('context')}"
        if result in FAILED and key not in seen["failed"]:
            seen["failed"].append(key)
            found.append({"ts": time.time(), "kind": "check failed",
                          "link": c.get("detailsUrl") or c.get("targetUrl") or url})

    merge = info.get("mergeStateStatus")  # 5. merge conflict, 6. ready to merge
    if merge and merge != UNKNOWN:
        before, seen["merge"] = seen["merge"], merge
        if before is not None and merge != before:
            if merge == CONFLICT:
                found.append({"ts": time.time(), "kind": "merge conflict", "link": url})
            elif merge in READY and before not in READY:
                found.append({"ts": time.time(), "kind": "ready to merge", "link": url})

    done.update(seen)
    return [] if record_only else found


def poll(state, agent, add):
    """First run only records what already exists, so old activity isn't replayed."""
    st = state.setdefault("github", {"prs": {}, "review_requests": None})
    record_only = not state.get("github_started")
    open_now = set()
    for pr in gh("search", "prs", "--author=@me", "--state=open", "--limit", LIMIT,
                 "--json", "url,repository") or []:
        url = pr["url"]
        open_now.add(url)
        seen = st["prs"].setdefault(url, {"reviews": [], "comments": [], "failed": [], "merge": None})
        for pointer in poll_pr(url, pr["repository"]["nameWithOwner"], seen, record_only):
            add(url, pointer)
    for url in list(st["prs"]):  # merged or closed: stop tracking
        if url not in open_now:
            del st["prs"][url]

    asked = [pr["url"] for pr in gh("search", "prs", "--review-requested=@me", "--state=open",
                                    "--limit", LIMIT, "--json", "url") or []]  # 3. review requests
    if st["review_requests"] is not None and not record_only:
        for url in sorted(set(asked) - set(st["review_requests"])):
            add(url, {"ts": time.time(), "kind": "review request", "link": url})
    st["review_requests"] = sorted(asked)
    state["github_started"] = True
