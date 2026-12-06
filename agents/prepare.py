"""Prepares an agent right before it starts, from its folder (agents/<agent>), so a change to an agent or its
shared instructions takes effect the next time the agent starts. Each agent's launch code calls it: run.py for the
always-running agents, asking.py for the on-demand ones. It writes:
- its settings for Claude (paths.STATE/<agent>-settings.json), if it's started with them: its own (they say
  everything about it), with the company sites its settings name;
- its instructions (CLAUDE.md in its work folder), if it has a work folder: its instructions.md, then those of
  each of the shared instructions its settings list ("instructions"), in order;
- its work folder marked as trusted;
- its connection to the MCP server (paths.STATE/<agent>-mcp.json)."""
import json
import os
import re

from general import paths
from general import env_files
from general import json_files
from general import config_helper

FILLED = paths.HOME / ".claude" / "agent-instructions"  # where the shared instructions go, with the profile filled in
NOT_FOR_CLAUDE = ("session", "ask", "instructions", "sites", "tasks", "receives", "company_sites", "tools", "may_ask", "may_send")  # the wiring
TOOL_TIMEOUT_MS = 60 * 60 * 1000  # how long Claude waits on an MCP tool: a review takes up to 30 minutes
CLAUDE_STATE = paths.HOME / ".claude.json"  # Claude's own state: which folders are trusted


def assemble(own):
    """(the agent's final settings for Claude, the shared instructions it takes): its own, without the wiring
    (NOT_FOR_CLAUDE: it's for the system)."""
    return {k: v for k, v in own.items() if k not in NOT_FOR_CLAUDE}, config_helper.shared_instructions(own)


def own_settings(agent):
    path = paths.AGENTS / agent / "settings.json"
    return json.loads(env_files.render(path.read_text())) if path.exists() else {}


def instructions(agent, taken):
    """Its instructions.md, then a line importing each of the shared instructions it takes (written, filled in, to FILLED)."""
    lines = [env_files.render((paths.AGENTS / agent / "instructions.md").read_text()).rstrip("\n")]
    for name in taken:
        source, target = paths.INSTRUCTIONS / f"{name}.md", FILLED / f"{name}.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(env_files.render(source.read_text()))
        lines.append(f"@{target}")
    return "\n".join(lines).lstrip("\n") + "\n"


def add_company_sites(settings, key):
    """Add the company's sites (the lines `KEY=site` in company.env) to the settings' sandbox. They live in
    company.env, not in the settings, so they stay with the company and out of the portable setup."""
    sites = [m.group(1).strip() for line in env_files.COMPANY.read_text().splitlines()
             if (m := re.match(rf"\s*{re.escape(key)}=(.*)$", line))]
    allowed = settings.setdefault("sandbox", {}).setdefault("network", {}).setdefault("allowedDomains", [])
    for site in sites:
        if site and site not in allowed:
            allowed.append(site)
    return settings


def hide_site_envs(settings):
    """Keep every website's .env (its database and sign-in) from the agent, as its settings do for the other secrets."""
    envs = [str(config_helper.site_env(s)) for s in config_helper.sites().values()]
    deny = settings.setdefault("permissions", {}).setdefault("deny", [])
    deny += [f"Read(/{env})" for env in envs if f"Read(/{env})" not in deny]
    files = settings.get("sandbox", {}).get("credentials", {}).get("files")
    if files is not None:
        files += [{"path": env, "mode": "deny"} for env in envs if {"path": env, "mode": "deny"} not in files]


def trust(workdir):
    """Mark the work folder as trusted, with its rule imports approved, so an unattended session doesn't stop to
    ask. Claude's running sessions write the same file, so it's only written when the folder isn't marked yet."""
    state = json.loads(CLAUDE_STATE.read_text()) if CLAUDE_STATE.exists() else {}
    project = state.setdefault("projects", {}).setdefault(str(workdir), {})
    marks = ("hasTrustDialogAccepted", "hasClaudeMdExternalIncludesApproved", "hasClaudeMdExternalIncludesWarningShown")
    if all(project.get(m) for m in marks):
        return
    project.update({m: True for m in marks})
    tmp = CLAUDE_STATE.with_name(CLAUDE_STATE.name + ".agent-tmp")
    tmp.write_text(json.dumps(state, indent=2))
    os.replace(tmp, CLAUDE_STATE)


def prepare(agent, workdir=None, claude_settings=True, domains_keys=()):
    """Prepare `agent`: `workdir` if it has one (its instructions and advisors go there), `claude_settings` if
    it's started with settings, `domains_keys` for company sites in its sandbox."""
    own = own_settings(agent)
    for key in domains_keys:
        add_company_sites(own, key)
    settings, taken = assemble(own)
    hide_site_envs(settings)
    if claude_settings:
        json_files.write(paths.STATE / f"{agent}-settings.json", settings)
    if workdir:
        workdir.mkdir(parents=True, exist_ok=True)
        (workdir / "CLAUDE.md").write_text(instructions(agent, taken))
        for old in (workdir / ".claude" / "agents").glob("*-advisor.md"):  # advisors were once copied here as subagents
            old.unlink()
        trust(workdir)
    connection = {"mcpServers": {paths.MCP_NAME: {"type": "http", "url": f"http://127.0.0.1:{paths.MCP_PORT}/{agent}",
                                                 "timeout": TOOL_TIMEOUT_MS}}}
    for name, site in own.get("sites", {}).items():
        if config_helper.site_env(site).exists():  # only once the website is installed
            connection["mcpServers"][name] = {"type": "http", "url": site["url"] + "/mcp",
                                               "headers": {"Authorization": env_files.site_login(config_helper.site_env(site))}}
    json_files.write(paths.STATE / f"{agent}-mcp.json", connection)


def prepare_agent(agent):
    """Prepare an always-running agent the way its settings say: in its work folder (named after it), with the
    company sites "company_sites" names in its sandbox."""
    settings = config_helper.agent_settings(agent)
    prepare(agent, workdir=paths.HOME / agent, domains_keys=settings.get("company_sites", []))

