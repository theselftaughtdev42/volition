# volition

Back office for Mackay Software: one small web app made of a shell plus modules. Invoicing produces branded A4 PDF invoices for clients chosen from a list; Subscriptions tracks what the business pays for on a cycle, its monthly and yearly cost in GBP, and what renews in the next 30 days; Assets lists what the business owns (computers, furniture and so on) and what each cost to buy.

## Setup

Requires Python 3.14, [uv](https://docs.astral.sh/uv/) and Pango, which [WeasyPrint](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#installation) renders PDFs with (`brew install pango`, or `apt install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`).

```sh
make install    # also installs the git hooks
make start      # http://127.0.0.1:3000, honours HOST and PORT
```

Also: `make dev` and `make format`.

## Checks

Each check is a Make target, and the git hooks (`.pre-commit-config.yaml`) and CI (`.github/workflows/ci.yml`) call the same targets, so they can't drift apart. Every tool is a dev dependency locked in `uv.lock`: upgrading one is a lockfile change.

| Target | Checks |
| --- | --- |
| `make lint` | ruff lint and format. The rule list is in `pyproject.toml`, with what's left out and why. |
| `make typecheck` | ty over `volition` and `tests`, every rule an error. A downgraded rule carries a comment saying why. |
| `make lock.check` | `uv.lock` matches `pyproject.toml`. |
| `make zizmor` | the GitHub workflows and Dependabot config, for security mistakes. |
| `make test` | the suite, natively. |
| `make coverage` | the suite with branch coverage of `volition`, which fails below 100% and lists the missing lines. Any `pragma: no cover` says why. |
| `make test.docker` | `make coverage` inside the `dev` image: production's runtime and Pango, plus the dev dependencies. |
| `make check` | lint, typecheck, lock.check, zizmor and coverage: what CI runs. |

The pre-commit hook refuses commits on `main`: work on a branch and open a pull request (`make release` is the one exception, for its version-bump commit). It checks exactly what is staged (unstaged changes are stashed while it runs): ruff on the staged Python files, ty and the suite over the whole project, the lock check when `pyproject.toml` or `uv.lock` changes, and zizmor when anything under `.github/` does. The suite takes about 6 seconds; if it grows past 15–20, move its hook to the pre-push stage.

CI runs on every pull request, push to `main` and `v*` tag: a native `static` job (lint, typecheck, lock check, zizmor) and a `test` job that runs `make coverage` in the `dev` image, so the PDFs are rendered with production's Pango. Actions are pinned to commit SHAs and Dependabot raises weekly grouped updates for actions, uv and Docker. Nothing enforces CI on `main` yet (#20).

## Docker

The image listens on port 8000, runs as the non-root `volition` user (uid 10001), and keeps its database at `/data/volition.db` (SQLite: the business, each module's data and settings). Mount a volume at `/data` and back up that file: it holds bank details and is never baked into the image. On a Linux host, a bind-mounted directory must be writable by uid 10001; a named volume needs nothing.

```sh
make docker.build && make docker.run    # mounts ./data
```

Releases are published by pushing a version tag (on `main`): the image is `ghcr.io/theselftaughtdev42/volition:<version>` (e.g. `:1.2.3`), by CI's `publish` job once `static` and `test` pass. `GET /health` backs the container healthcheck.

Behind a reverse proxy, set `ALLOWED_HOSTS` to every `Host` the app will see: the public domain the proxy forwards and the name in-network health checks use (e.g. `volition.example.com,volition`).

To cut a release, run `make release BUMP=patch` (or `minor`/`major`, or `V=1.2.3`) from a clean `main` that matches `origin/main`. It runs lint and tests, bumps the version in `pyproject.toml` and `uv.lock`, commits, tags `vX.Y.Z` and asks before pushing.

## Using it

Volition opens on a home page with a card per module. Every page has the top nav (each module, then Business), plus the current module's own pages.

On the first run every page redirects to ask for what's missing:

1. `/business`: who the business is. The trading and legal names, address, email, website, company number and where it is registered, and VAT number. Every module can use them; invoices print them.
2. `/invoicing/settings`, when you first open Invoicing: the invoice defaults (first invoice number, whether VAT is ticked, unit, line items with description, detail and rate, and notes), payment terms and bank details.

Both can be changed on those pages later.

There is no login, so anyone who can reach the port can use the app. Form posts from other websites are rejected (by `Sec-Fetch-Site`, else `Origin`), so a page you visit can't change the bank details behind your back, and requests for hostnames outside `ALLOWED_HOSTS` are refused.

## Invoicing

The invoice form is at `/invoicing/`, clients at `/invoicing/clients` and settings at `/invoicing/settings`.

### Numbering and dates

Invoice numbers are `MS-` plus a zero-padded integer. The form suggests the next one: the first invoice number from the settings, then the last generated number + 1. The number can be overridden; regenerating an older invoice never winds the counter back. Raising the first invoice number above the counter jumps ahead.

The period defaults to the current calendar month, the issue date to today (in `TIMEZONE`), and the due date (if left blank) to issue date + the payment terms.

### Clients

Each client has bill-to details (name, contact, address, email) and optional invoice defaults: VAT, unit, line items (description, detail and rate; quantities are entered per invoice) and notes. Anything a client leaves unset falls back to the invoicing settings.

The invoice form bills whichever client is chosen from its dropdown, exactly as stored: fix a client's details on its page rather than on the invoice. Choosing a client replaces the VAT, unit, line items and notes with that client's defaults. A lone client is preselected; with several, one must be chosen. Names are unique, ignoring case, and client ids are UUIDv7s.

### Invoice rules

- Everything is in GBP. Quantities and rates are whole numbers (rates in whole pounds); money is integer pence internally.
- `lineTotal = quantity × rate`; `vat = subtotal × 20%` (`VAT_PERCENT` in `volition/invoicing/invoices.py`) when the VAT box is ticked; `total = subtotal + vat`.
- Unticked VAT hides the VAT row and the VAT number.
- Dates print as `19 Sep 2026`, the period as `1 Sep – 30 Sep 2026`, money as `£4,250.00`.
- Long invoices continue onto further pages with the table header repeated; the totals block never splits.

## Environment

| Variable | Default | |
| --- | --- | --- |
| `PORT` | `3000` | Used by `python -m volition` (and `fastapi dev`/`run`, whose own default is 8000). |
| `HOST` | `127.0.0.1` | Used by `python -m volition`. Set `0.0.0.0` to listen beyond localhost. |
| `ALLOWED_HOSTS` | `127.0.0.1,localhost,[::1]` | Comma-separated hostnames the app answers to; other `Host` headers get a 400 (guarding against DNS rebinding). Add yours when serving under a domain name or LAN address, or `*` to allow any. Read at startup. |
| `TIMEZONE` | `Europe/London` | The business's time zone, as an IANA name (e.g. `UTC`, `Europe/Dublin`). It decides what "today" is, for the invoice form's default dates. An unknown name stops the app starting. |
| `DATA_DIR` | `./data` | Holds `volition.db` (SQLite: the business, plus each module's data and settings). Persist it across deploys. |

## Adding a module

Volition is a modular monolith: one process, one image and one SQLite file. `volition/core` is the shell (home page, nav, Business, shared styling, database plumbing, migrations, security middleware); each module is a sibling package such as `volition/invoicing`.

### The contract

A module exposes a `Module` (`volition/core/modules.py`):

- `slug`: e.g. `invoicing`. Its URL prefix, template namespace, migration namespace and table prefix. Never `core`.
- `title` and `description`: shown on the home page card and in the top nav.
- `router`: a FastAPI `APIRouter`, mounted at `/<slug>`. Every route already requires the Business to be saved.
- `nav`: the module's own pages as `NavLink(title, path)`, in order, with paths relative to the prefix (`"/"` is the module's home).
- `migrations`: its schema, one SQL script per version.
- `templates`: its template directory. Build the module's Jinja environment with `volition.core.templates.environment({slug: directory})` so its pages can extend the shell's `base.html` and are loaded as `<slug>/page.html`.

A module owns its first-run setup: a dependency that raises `SetupIncomplete(path)` (`volition/core/web/deps.py`) redirects there, as invoicing does for `/invoicing/settings`.

### Registration

Modules are registered explicitly, in order, in the composition root, `volition/app.py`:

```python
app = create_app([invoicing.module, savings.module], PRE_MODULE_UPGRADE)
```

That's the only place that names every module. Nothing is discovered automatically.

### Dependency rules

- Core imports no module.
- Modules import from core and themselves, never from each other.
- Only the files directly in `volition/` (the composition root) may import every module.

`tests/core/test_boundaries.py` enforces this.

### Tables and migrations

Prefix every table with the slug (`invoicing_clients`, `invoicing_settings`). Each module's migrations are a tuple of SQL scripts (see `volition/invoicing/store/schema.py`). On startup, core's are applied first, then each module's in registration order, all in one transaction. The `schema_versions` table records how many of each module's scripts have run. The lists are append-only: add a new script for each change and never edit one that has been applied.
