# Oden

## Project Overview
Oden is a Signal-to-Obsidian bridge that receives Signal messages via `signal-cli` and saves them as Markdown files. It's a Python asyncio application connecting to signal-cli's JSON-RPC TCP socket.

## Architecture
```
┌─────────────┐     ┌──────────────┐     ┌──────────────┐
│ System Tray │────►│ s7_watcher   │◄───►│ signal-cli   │
│ (pystray)   │     │ (entry point)│     │ TCP:7583     │
└─────────────┘     └──────┬───────┘     │ (daemon mode)│
                           │             └──────────────┘
                ┌────────────┼────────────────┬────────────┐
                │            │                │            │
          ┌────────▼──────┐ ┌───▼──────────┐ ┌───▼────────┐ ┌─▼───────────┐
          │signal_listener│ │ web_server   │ │ config.py  │ │messages_db/ │
          │ + orchestrator│ │ (GUI/API)    │ │ config_db  │ │pipelines_db │
          └───────┬───────┘ └──────┬───────┘ │ (SQLite)   │ │ (SQLite)    │
               │                │         └────────────┘ └─────────────┘
          ┌───────▼───────┐  ┌─────▼────────────────────────┐
          │processing +   │  │ web_handlers/                │
          │template_loader│  │ setup/config/groups/messages │
          │(fallback flow)│  │ pipelines/templates/accounts │
          └───────────────┘  └──────────────────────────────┘
```

- **s7_watcher.py**: Entry point. Manages signal-cli subprocess, TCP connection, startup tasks, web GUI, tray icon. Starts `subscribe_and_listen()` as a background task in the lifecycle loop
- **signal_listener.py**: Owns the TCP reader loop (`_reader_loop`) and receive-notification processing; persists raw messages first when DB-first is enabled
- **processing.py**: Core fallback logic. Parses messages, handles commands (`#help`), reply-append, file I/O. `process_message()` returns a `ProcessOutcome` (action, reason, path) that the generic pipeline reports to the Flöde view
- **routing.py**: Vägval and branches (grenar). `resolve_branch()` picks a branch from the message's source (`source:tak`, `group_id:`, `group:`, `source:direct`, else the default); the orchestrator records it as a `router` run and then runs the branch's steps. Ignore branches have no steps (status ignored). A step's `config` overrides the pipeline's global settings for that branch only — read them with `routing.step_settings(name, cfg.PIPELINE_SETTINGS)`. Stored as config key `routing`; `config._migrate_routing()` derives it once from the legacy `enabled_pipelines` + `group_filter`
- **report_formats.py**: Rapportformat — report formats defined as data in config key `report_formats` (headers, fields, sections, required, TNR field, file prefix, optional sandboxed Jinja body template). `FormatReportPipeline` is a `StructuredReportPipeline`, run as step `format:<id>` in a branch; `STARTERS` are the built-ins as editable starting points, and `pipelines/builtin.py` runs 7S, FORS and SCRIM on them (changing a starter template changes those notes); PEDARS still has its own code. API in `web_handlers/format_handlers.py`, UI in `formats.js`
- **pipelines/tak_text.py**: TAK → text pre-step. The listener stores the raw CoT (`_cot_xml`) with the message; this step re-renders it with the branch's settings via `tak.listener.render_message()` and hands later steps the new message (`last_transformed`; orchestrator records it as outcome `transform`). Always first in a branch (`routing.PRE_STEP`); `routing.add_pre_step` migrates it in once (routing version 2)
- **dry_run.py**: Testruta — `dry_run(msg_data)` shows the vägval, each step's outcome and reason, and the file that would be written, without writing, sending or storing anything. Report pipelines expose `preview()` (shares `_prepare()` with `run()`); the fallback uses `processing.preview_message()`. Keep these in step when a pipeline gains a new side effect
- **flow_db.py**: Read model for the Flöde tab — joins `raw_messages` with the latest attempt of `pipeline_runs` and the reason each pipeline gave. Pipelines explain themselves by setting `last_reason` / `last_side_effect` / `last_output_file` (the orchestrator clears them before each run)
- **config.py**: Loads config from `config_db`, exports constants like `VAULT_PATH`, `SIGNAL_NUMBER`, `TIMEZONE`
- **config_db.py**: SQLite config database (`config.db`). Key-value store with type-aware serialization, integrity checking
- **app_state.py**: Singleton application state — holds references to writer, signal-cli process, web runner, tray icon. Central JSON-RPC dispatcher: `send_jsonrpc()` registers Futures by request id, `dispatch_line()` routes incoming lines (RPC responses → Futures, notifications → queue)
- **tray.py**: System tray icon via pystray. Start/stop toggle, open web GUI, quit. Blocks main thread on macOS (NSApplication)
- **formatting.py**: Filename sanitization, path generation, display formatting
- **signal_manager.py**: Starts/stops the signal-cli subprocess
- **web_server.py**: aiohttp web server (dashboard only — there is no setup wizard; `config.bootstrap()` creates defaults on first start)
- **web_handlers/**: Route handlers — `signal_connect_handlers.py` (connect Signal from the Signal tab when it is off: QR link, register, use existing account, disable), `obsidian_handlers.py` (vault status, install `.obsidian` template), `config_handlers.py` (CRUD, export), `group_handlers.py` (ignore/whitelist, join, invitations, group admin via updateGroup), `template_handlers.py` (Jinja2 editor, preview), `account_handlers.py` (multi-account: list, link, activate, delete, force-delete), `contact_handlers.py` (list, refresh, edit contacts via updateContact), `message_handlers.py` (message observability, reprocess, and the Flöde API `/api/flow`)
- **template_loader.py**: Jinja2 template engine for report formatting. Templates loaded from config_db or files, with LRU cache and validation
- **attachment_handler.py**: Downloads and saves Signal attachments to vault subdirectories. Uses `app_state.send_jsonrpc()` for attachment fetching (routed through central dispatcher)
- **path_utils.py**: Path validation, sanitization, directory operations. When `ODEN_HOME` env var is set (Docker), the home-directory constraint is relaxed
- **log_utils.py**: Logging setup with file rotation, log level persistence
- **log_buffer.py**: In-memory log buffer for web GUI display
- **bundle_utils.py**: PyInstaller bundle path detection, `ODEN_HOME` env var support (highest priority), pointer file resolution

## Key Patterns

### Async JSON-RPC Communication
All signal-cli communication uses JSON-RPC over TCP. signal-cli runs in **multi-account daemon mode** (no `-u` flag), so all RPC calls include an `account` parameter.

Preferred pattern — use the central dispatcher:
```python
from oden.app_state import get_app_state
response = await get_app_state().send_jsonrpc("methodName", params={"account": cfg.SIGNAL_NUMBER, ...})
```

Fire-and-forget pattern (no response needed):
```python
json_request = {"jsonrpc": "2.0", "method": "methodName", "params": {"account": cfg.SIGNAL_NUMBER, ...}, "id": request_id}
writer.write((json.dumps(json_request) + "\n").encode("utf-8"))
await writer.drain()
```

**Important:** Never read directly from `reader` — all responses are routed through `app_state.dispatch_line()` by the background `_reader_loop` task.

### Config Constants
Config is stored in SQLite via `config_db`. Module-level constants are loaded from the database at startup:
```python
from oden.config import VAULT_PATH, SIGNAL_NUMBER, TIMEZONE
```
For direct database access (read/write individual settings):
```python
from oden.config_db import get_config_value, set_config_value
```

### Message Flow
1. Messages arrive via `receive` method notifications
2. `process_message()` extracts envelope, checks ignore rules
3. Commands (`#help`) → look up keyword in `responses` table in config_db
4. Reply append: quoted replies within 30 min can append to existing file
5. Messages prefixed with `++` are treated as normal messages (legacy `++` append removed)
6. New messages → create timestamped markdown file in `vault/{group_name}/`

## Development

### IMPORTANT: Never modify the local environment
Never run scripts, migrations, or commands that modify the user's local environment (databases like `~/.oden/config.db`, config files outside the repo, etc.) unless explicitly asked. Code changes should be tested via snapshot builds from the CI pipeline, not by running directly against the local setup.

### Environment Setup
macOS uses externally-managed Python (PEP 668), so use a virtual environment:
```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install -e ".[tray]"
```

Use the same major.minor version as CI from `.python-version` (currently `3.14`).

The `.venv/` directory is gitignored.

### Commands
```bash
source .venv/bin/activate       # Activate virtual environment (required)
pip install -e ".[tray]"        # Install in dev mode (with system tray support)
pytest                          # Run tests
pytest --cov=oden               # With coverage
ruff check . && ruff format .   # Lint and format
python -m oden                  # Run application
```

**IMPORTANT:** Always run `ruff check . && ruff format .` before committing to fix lint errors.
Before push, run `scripts/pre_push_checks.sh` (or enable repo hook with `git config core.hooksPath .githooks`).

### Web GUI
A web interface runs automatically at `http://127.0.0.1:8080` (localhost only, or `0.0.0.0:8080` in Docker via `WEB_HOST` env var).

**First start** (no wizard): `config.bootstrap()` creates `ODEN_HOME`/`~/.oden` and `config.db` with defaults (Signal off; vault from `ODEN_VAULT` if set) and the browser opens the dashboard. If Signal is on but its account is missing, Oden runs without Signal for that run (`config.SIGNAL_OFF_REASON`). See `docs/FIRST_START.md`.

**Dashboard mode** (normal operation) — tabs:
- **Flöde**: everything that comes in, per source, with the pipeline route, the reason for each step, raw envelope, written file, all runs/events, reprocess (replaced the old Meddelandehantering tab)
- **Grundläggande**: timezone, append window
- **Obsidian**: vault path, directory structure, install Oden's `.obsidian` settings
- **Signal**: everything Signal, as sub-tabs (`showSignalPane()`): Konton (list, link via QR, activate, delete, force-delete), Grupper (branch per group, join via invite link, invitations, group admin), Kontakter, Kommandosvar, Inställningar (number, display name, startup message, signal-cli, Signal protocol, restart signal-cli, Signal on/off); when Signal is off, Konton shows *Koppla Signal*
- **TAK**: everything TAK (status, QR connect, connection, certificates, inbound CoT, test marker)
- **Pipelines**: vägval (source → branch, default branch), branches as columns with their steps and 24 h stats, a detail panel for the selected branch or step (rename, default, on/off, order, per-branch vault subdir, links to Flöde filtered by branch/step outcome), Rapportformat editor (`formats.js`, `/api/report-formats`), fallback per branch (folder, or off = only in Flöde), Testruta (dry run), global per-pipeline settings, template editor — `routing.js` + `GET/PUT /api/routing`, `POST /api/pipelines/test`
- **Avancerat**: log level, storage (`raw_message_retention_days`, `raw_message_max_mb`, stats, clean now — `retention_db.run_retention_loop` runs at startup and hourly from the lifecycle, independent of Signal), Oden home directory (`config.change_oden_home()`: copy to an empty dir or switch to one with a `config.db`; applies after restart; locked when `ODEN_HOME` is set)
- Live logs (polls every 3 seconds) and a shutdown button

**Security:** The web GUI has no authentication. By default it binds to `127.0.0.1` (loopback only). Setting `WEB_HOST=0.0.0.0` (e.g. in Docker) exposes an unauthenticated admin API on all interfaces — protect it with a firewall or reverse proxy, or keep it loopback-only.

**Tray icon:** On macOS, a system tray icon (pystray) provides start/stop, open GUI, and quit buttons. `pystray` and `Pillow` are optional extras (`pip install .[tray]`). Falls back to terminal-only mode if unavailable (always the case in Docker).

### Docker
Oden is distributed as a multi-arch Docker image (`linux/amd64`, `linux/arm64`) alongside the macOS DMG. The DMG is built for Apple Silicon (arm64) only — Intel Macs use the Docker image, same as Linux.

Key environment variables for Docker:
- `ODEN_HOME=/data` — where config.db and signal-data live (volume mount)
- `ODEN_VAULT=/vault` — vault path used on first start (volume mount)
- `WEB_HOST=0.0.0.0` — bind web GUI to all interfaces

```bash
docker compose up -d  # Uses docker-compose.yml in repo root
```

### Versioning
- `__version__` in `oden/__init__.py` is set to `0.0.0-dev`
- CI injects actual version from git tag or commit SHA during build
- Don't manually update version - it's managed by the release workflow

### Snapshot Releases
Every push to `main` triggers a macOS DMG build and a multi-arch Docker image push to `ghcr.io`, and creates a **snapshot pre-release** on GitHub:
- Version is set to `snapshot-<short-sha>` (e.g., `snapshot-abc1234`)
- Docker image tagged `snapshot-<short-sha>` is pushed to GitHub Container Registry
- The snapshot release is tagged `snapshot-<short-sha>` and marked as pre-release
- Each new snapshot deletes all previous snapshot releases first
- Snapshot releases are **not** shown as the "latest release" on GitHub

### Versioned Releases
For stable releases, use git tags:
1. Update `CHANGELOG.md` with new version section
2. Commit changes to a feature branch
3. Create a pull request to `main`
4. Wait for required status checks to pass (2 checks required)
5. Merge the pull request
6. Create annotated tag on main: `git tag -a v0.5.0 -m "description"`
7. Push tag: `git push origin v0.5.0`
8. GitHub Actions builds macOS DMG, pushes Docker image to ghcr.io, and creates a versioned release

**IMPORTANT:** Once a tag has been pushed and a build has started, that tag is immutable. Never delete and recreate a tag - always create a new patch version (e.g., v0.9.1 → v0.9.2).

**Note:** Direct pushes to `main` are blocked by branch protection rules. All changes must go through pull requests with passing status checks.

## Testing Guidelines
- Tests are in `tests/` using pytest
- The full test suite (~220 tests) runs in about **10 seconds** — always wait for it to finish
- Mock config values when testing: patch `oden.config.VAULT_PATH` etc.
- Don't get stuck fixing difficult tests - note the issue and move on
- **Hanging tests**: If tests appear to hang, use `terminal_last_command` to check what's running

### Terminal Usage
- **Reading output**: Run commands in a **background terminal** (`isBackground=true`), then use `get_terminal_output` with the returned terminal ID to read the full output. This is the most reliable method.
- **Do NOT** create temporary files, pipe to `tee`, or use redirection tricks like `2>&1`, `| tail`, `| head`, `echo $?`. Just run commands straight up.
- `terminal_last_command` can be used but may return output from the wrong terminal when multiple terminals are open. Prefer `get_terminal_output` with a specific terminal ID.

### Useful Commands
```bash
# Testing
pytest                                    # Run all tests
pytest -q                                 # Quiet output (just summary)
pytest -k "not Screenshots"               # Skip slow Playwright tests
pytest tests/test_processing.py            # Run one test file
pytest -k "test_append"                    # Run tests matching a name pattern
pytest --cov=oden                          # With coverage

# Linting (run before committing)
ruff check .                              # Check for lint errors
ruff format --check .                     # Check formatting
ruff check . && ruff format .             # Fix both

# Git / GitHub CLI
gh pr view --json comments                # View PR comments (pipe through cat to avoid pager)
gh pr edit <number> --body-file file.md   # Update PR description from file
gh pr list --state open                   # List open PRs
gh pr checks                              # View CI check status for current branch
```

## File Naming Convention
Markdown files: `DDHHMM-{phone}-{name}.md` (e.g., `161430-46701234567-Nicklas.md`)

## Swedish Context
- UI messages and config comments are in Swedish
- Default timezone: `Europe/Stockholm`
- The app is designed for Swedish Home Guard (Hemvärnet) intelligence reports

## GIT
All features should be developed in feature branches and merged via pull requests to `main`. Direct pushes to `main` are blocked by branch protection rules. 

Make shure to pull the latest `main` before starting a new feature branch to minimize merge conflicts. 