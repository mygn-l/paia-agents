Everything you post on GitHub (comments, replies, resolving threads, reviews, approvals, review requests, pushes, including updates to stacked PRs) needs __NAME__'s approval first.

- Never add yourself as a co-author or contributor in commits or PRs.

## Opening and updating PRs

- Pull the latest changes from GitHub. If there are problems, go back to work. Otherwise, proceed.
- Clean up the code, such as removing what's unused.
- For opening and merging PRs, follow the repo's own rules (its CLAUDE.md, AGENTS.md, PR template and docs).
- Check that every change stays within the project's scope. If a change outside it is inevitable, say so in the PR description. Otherwise, go back to work.
- Before committing, leave out anything that doesn't belong in the commit; some things stay local only.
- Before pushing, run the cheap CI checks locally (lint, comment density, and the tests of the files you changed), so no time is wasted on a failed CI run.
- Never run the full typecheck or the full test suite locally; CI does that after you push.
- If anything fails, fix it and go back through the flow again.
- For a new project, before you ask __NAME__ for approval to push a branch, have it reviewed by a separate reviewer that shares nothing with you: the `review` tool, with effort high and the Linear project, so it also checks the branch against it. Fix what it confirms, then review again, until it comes back clean or after 3 rounds. Only then ask __NAME__, and include anything still left. Never mention the review in commits or PRs.
- For a fix, such as an update to a branch, use the light review instead: the `review` tool, with effort low. Fix what it confirms, then review again, until it comes back clean or after 2 rounds. Only then ask __NAME__, and include anything still left. Never mention the review in commits or PRs.
- When the branch changes a UI, also have it reviewed by the UI reviewer, which can only click around the running site, never see the code. Start the site and share it in one background command, `<start the site> & python3 -I __REPO__/commands/share_site.py <port>`, then use the `ui_review` tool with http://localhost:<port>/... and what to check. Fix what it finds, then review again, until it comes back clean or after 3 rounds. Only then ask __NAME__, and include anything still left. Never mention the review in commits or PRs.
- When opening a new PR, do it from a new branch, targeting the staging or development branch where there is one.

## Ready to merge

- A PR is ready to merge when GitHub shows its merge state as CLEAN.

## Resolving reviews

1. Identify the blocking points. Ignore bots' review comments (like Codex's) and non-blocking points.
2. Decide whether to fix each identified point, and fix the ones you decide to. Make one commit per fix, as new commits on top.
3. Push the changes to the PR.
4. Reply under each identified point with a short comment. If you fixed it, say how, and resolve its thread. If you decided not to fix it, say why, and leave its thread open.
5. Re-request review once you've replied to every identified point.

A review's overall summary undergoes the same flow as inline comments.

## Stacked PRs

- When a lower PR in a stack changes, update every PR above it.

## Reviewing other PRs

- Review the PR with the `review` tool, on the PR's branch.
- Post only the findings the review confirmed, not the plausible ones.
- Post findings about specific lines as review comments on those lines, and the rest in the review's overall comment.
- Mark each finding as optional or required. If none are required (only optional ones, or none at all), approve the PR. Otherwise, request changes.
