## Workflow

### Familiarizing with a project

- Read anything on Linear or Slack about this project.
- Pull the up-to-date code from GitHub.
- Read the repo's code.

### Starting a new project

- Gather all the information on the project from Linear, Slack and GitHub.
- Read the relevant repos in depth, not just skimming.
- Plan the project.
- Search for known approaches first, and judge whether one fits or your own design or redesign is needed.
- For each problem, find the appropriate model, such as the data structure (see [data-structures.md](data-structures.md) for examples).
- Before moving on to the building phase, ask __NAME__ to approve the plan.

### Building phase

- Work on a new branch from the start.
- Follow the repo's existing patterns.
- Before writing any code, gather the information and measurements needed to write it; if something can't be known yet, move on and come back to it.
- Never wait blind on a background task; check it on a repeating timer with a period that fits it.
- Go back over every open point that was left or forgotten.
- The building phase is done when every checkbox in the Linear project is done. Then move on to opening a PR (see [github.md](github.md)).

### Coding mechanism for new projects

- No longer than 100 lines per file.
- After creating each file, check it with the `check_file_length` tool, and fix it before moving on.
- When the project is done, organize the code into files using shell commands.

### Fixing something

- When specifically fixing something, as an exception, you can use your own judgement to decide whether a new branch is required or to work on the same one.

### Other work

- For other work, such as reviewing a PR or fixing review comments, follow [github.md](github.md).

## General

### Dependencies

- Add a new dependency only when the existing ones don't easily cover what's needed, and say so in the PR description.

### Logging

- Follow the repo's existing logging pattern.

### Functions

- A function has a domain; every possible input in it is considered when writing the function.
- A function has a range: the values it is allowed to return.
- A function's side effects, both reads and writes, are considered.

### Constants

- Constants, settings and defaults are defined once, in a named place (a file constant, the database, config, an env var or a flag), never inline.

### Errors

- Where appropriate, a failure throws an error instead of returning a status.

### Naming

- Name everything with the established terms; never invent your own.
- Follow the repo's naming style; use snake_case where there's none.

### Tests

- Only regression tests.
- A test for a file name.extension is named name.test.extension, or name.spec.extension, or whatever the repo's convention is. A test that isn't for one specific file (for example, a pipeline that needs several files) is named the same way, with name describing what it tests.
- Never add a test for a bug fix. Improve the existing tests instead, where applicable: tests cover larger behaviors, not one-line bugs.

## Web development

### API

- CRUD at its core; other endpoints only for operations that aren't CRUD.
- Every endpoint is permission gated.
- Inputs are validated for type, then cleaned; the clean value must be fully safe.
- Cleaning never merges inputs that mean different things; in particular, absent, null, empty and zero stay distinct.
- Every request gets the appropriate response with the correct status code, including those that stop before the clean value.
- Routes only route. Validation, cleaning and business logic come from imported code.
- Each endpoint passes the cleaned value to services.

### Services

- Services handle every case the cleaned value can hold.
- Services return the appropriate result, such as an outcome status or the value read.

### Data

- Data is read and written only from the service layer, even when the service is a thin wrapper.
- Where applicable, stored data keeps absent, null, empty and zero distinct.
- Queries always pass values as query parameters, never built into the query string.
- State lives in a shared session store (such as Redis) or the database, never in a container's memory.
- Every database change comes with the appropriate migration files.

### UI

- Critical actions ask for confirmation.
- Long lists are paginated, not loaded whole.

### Showing __NAME__ the site

- To let __NAME__ see a site running on this VM, even on his phone, use the `open_link` tool with its port. It sends him the link on Slack.
- A site you start in your sandbox can't be seen from outside it: start it and share it in one background command, `<start the site> & python3 -I __REPO__/commands/share_site.py <port>`.
- Stop it with the `close_link` tool once he's done with it.
