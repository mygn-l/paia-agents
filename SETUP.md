# Setting up the agents

The base is set up at `~/paia`, and this repo is at `~/paia-agents`. Set up the agents with the user, in this order.

Every value in profile.env and company.env is the user's own, and so are the Slack tokens. Never ask for one in the chat, never print or read one back, never commit these files, and never send their values anywhere: ask the user to fill the keys themselves with `! nano <file>`, then tell you when it's done. To check both files without showing any value: `python3 -I -c "import sys; sys.path.insert(0, 'general'); import paths, env_files; env_files.profile(); env_files.company(); print('OK')"` names any missing key.

1. **The Slack app**: only for a new workspace, see "The Slack app" below. Skip it if the user's app already exists.
2. **profile.env and company.env**: copy each from its `.example`, `chmod 600`, and have them fill it, as the example files' comments explain.
3. **From the base**: the agents need Google Chrome, Docker and LibreOffice. Install any that's missing, as `~/paia/SETUP.md` says.
4. **Install**:
   - **System packages**: `bubblewrap socat tmux`.
   - **The sandbox**: turn off Ubuntu's restriction on it, also after reboots: `kernel.apparmor_restrict_unprivileged_userns=0` (with sysctl, and in `/etc/sysctl.d/60-claude-sandbox.conf`), and disable the `bwrap-userns-restrict` AppArmor profile if there is one. Check: `bwrap --ro-bind / / --dev /dev --proc /proc --unshare-user --unshare-pid true`.
   - **The state folder**: `~/.agent-state`, mode 700.
   - **The UI reviewer's Chrome control**: `@playwright/mcp`, installed with npm into `~/.agent-state/ui-reviewer`.
   - **Services**, systemd, each its own: as the user, with `HOME` set and `PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin`, in the home folder, after the network, left off. Every one but `alerts` is in an `agents.slice` limited to `CPUQuota=150%` all together, and appends its error output to `~/.agent-state/agent-errors.log`, which `alerts` sends to the user. None restarts by itself: one that fails stays stopped until the user starts it again.
     - `agent@.service`, one per always-running agent (`agent@developer`, `agent@secretary`, `agent@admin`): `python3 -I ~/paia-agents/agents/run.py %i`. It runs the agent and its own triggers.
     - `usage-guard`: `python3 -I ~/paia-agents/usage-guard/usage_guard.py`.
     - `mcp-server`: `python3 -I ~/paia-agents/mcp-server/server.py`.
     - `alerts`: `python3 -I ~/paia-agents/alerts/alerts.py`.
5. **Turning it on**: ask the user whether to turn the agents on now. If yes, run `bash start.sh`. `bash stop.sh` turns them off, and `bash restart.sh` does both.
6. **Done**: tell the user what's running: the developer, the secretary, and their own session, admin (`tmux -L admin attach`, or from claude.ai/code).

## The Slack app

Only for a new company or workspace; skip it if the user's Slack app already exists. Walk the user through it:

1. At https://api.slack.com/apps, they click "Create New App", choose "From a manifest", pick the workspace, and paste this manifest (give it to them):
   ```
   display_information:
     name: claude2
   features:
     app_home:
       home_tab_enabled: false
       messages_tab_enabled: true
       messages_tab_read_only_enabled: false
     bot_user:
       display_name: claude2
       always_online: true
   oauth_config:
     scopes:
       user:
         - channels:history
         - channels:read
         - chat:write
         - groups:history
         - groups:read
         - im:history
         - im:read
         - mpim:history
         - mpim:read
         - search:read
         - users:read
       bot:
         - chat:write
         - files:write
         - im:write
   settings:
     org_deploy_enabled: false
     socket_mode_enabled: false
     token_rotation_enabled: false
   ```
2. They click "Install to Workspace" (a workspace admin may have to approve it).
3. Under "OAuth & Permissions", they copy the "User OAuth Token" (`xoxp-...`) into `company.env` as `SLACK_USER_TOKEN`, and the "Bot User OAuth Token" (`xoxb-...`) as `SLACK_BOT_TOKEN`, typing them into the file themselves.
4. In claude.ai, under Settings, Connectors, they connect Slack to the new workspace: the agents read channels through it.

The manifest turns on the app's Messages tab, so the user can message the app; if they create the app by hand instead, they must check "Allow users to send Slash commands and messages from the messages tab" under "App Home". The rules call the app by the `SLACK_APP` name in `profile.env` (`claude2`); if they name it differently, `SLACK_APP` must match. No public address is needed: the poller checks Slack by itself.
