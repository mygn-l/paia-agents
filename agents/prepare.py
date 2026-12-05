"""Prepares an agent right before it starts, from its folder (agents/<agent>), so a change to an agent or a
skill takes effect the next time the agent starts. Each agent's launch code calls it: run.py for the
always-running agents, asking.py for the on-demand ones. It writes:
- its settings for Claude (paths.STATE/<agent>-settings.json), if it's started with them: its own (they say
  everything about it), then those of the skills it takes, with the company sites its settings name;
- its instructions (CLAUDE.md in its work folder), if it has a work folder: its instructions.md, then those of
  each skill its settings list ("skills"), in order;
- its work folder marked as trusted;
- its connection to the MCP server (paths.STATE/<agent>-mcp.json)."""
import json
import os
import re

import paths
import env_files
import json_files
import config_helper
import server

FILLED = paths.HOME / ".claude" / "agent-skills"  # where the skills' instructions go, with the profile filled in
NOT_FOR_CLAUDE = ("session", "ask", "skills", "tasks", "receives", "company_sites", "tools", "may_ask", "may_send")  # the wiring
CLAUDE_STATE = paths.HOME / ".claude.json"  # Claude's own state: which folders are trusted


def render(text):
    """The text with every __NAME__-style placeholder filled in: the profile's values (__NAME__, __EMAIL__, ...),
    the repo's folder (__REPO__) and the home folder (__HOME__). Raises on one it doesn't know."""
    values = {**env_files.profile(), "REPO": str(paths.REPO), "HOME": str(paths.HOME)}

    def fill(match):
        if match.group(1) not in values:
            raise KeyError(f"unknown placeholder {match.group(0)}")
        return values[match.group(1)]
    return re.sub(r"__([A-Z][A-Z_]*[A-Z])__", fill, text)


def merge(base, more):
    """Join two settings: lists are joined (nothing repeated); objects are merged key by key."""
    if isinstance(base, dict) and isinstance(more, dict):
        return {**base, **{k: merge(base[k], v) if k in base else v for k, v in more.items()}}
    if isinstance(base, list) and isinstance(more, list):
        return base + [x for x in more if x not in base]
    return more


def assemble(own):
    """(the agent's final settings for Claude, the skills it takes): its own, and those of each
    skill it takes, without the wiring (NOT_FOR_CLAUDE: it's for the system), and without a skill's tools."""
    taken = config_helper.taken(own)
    unknown = [p for p in taken if not (paths.SKILLS / p / "instructions.md").exists()]
    if unknown:
        raise SystemExit(f"no such skill: {', '.join(unknown)} (skills are the folders in {paths.SKILLS})")
    settings = {k: v for k, v in own.items() if k not in NOT_FOR_CLAUDE}
    for skill in taken:
        path = paths.SKILLS / skill / "settings.json"
        if path.exists():
            settings = merge(settings, {k: v for k, v in json.loads(render(path.read_text())).items() if k not in ("tools", "mcp", "site")})
    return settings, taken


def own_settings(agent):
    path = paths.AGENTS / agent / "settings.json"
    return json.loads(render(path.read_text())) if path.exists() else {}


def instructions(agent, taken):
    """Its instructions.md, then a line importing each skill's instructions (written, filled in, to FILLED)."""
    lines = [render((paths.AGENTS / agent / "instructions.md").read_text()).rstrip("\n")]
    for skill in taken:
        source, target = paths.SKILLS / skill / "instructions.md", FILLED / f"{skill}.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(source.read_text()))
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
    connection = server.connection(agent)
    for skill in taken:
        connection["mcpServers"].update(config_helper.skill_settings(skill).get("mcp", {}))
        if site := config_helper.site(skill):
            connection["mcpServers"][skill] = {"type": "http", "url": site["url"] + "/mcp",
                                                "headers": {"Authorization": env_files.site_login(config_helper.site_env(site))}}
    json_files.write(paths.STATE / f"{agent}-mcp.json", connection)


def prepare_agent(agent):
    """Prepare an always-running agent the way its settings say: in its work folder (named after it), with the
    company sites "company_sites" names in its sandbox."""
    settings = config_helper.agent_settings(agent)
    prepare(agent, workdir=paths.HOME / agent, domains_keys=settings.get("company_sites", []))

