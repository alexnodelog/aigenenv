---
name: python-web-release
description: Set up the toolchain (Tailwind standalone CLI, vendored htmx), write the Dockerfile, the body-size limit and the smoke test, configure CI, deploy, back up, and roll back a web-python app (Streamlit or FastAPI + htmx) on Render with Neon. Use when creating or changing the Dockerfile, assets/app.css, static/vendor/htmx.min.js, the request body limit, tests/smoke/, CI or backup workflows, when a release carries a file under migrations/versions/, when a deploy or a post-deploy check fails, or when rolling back.
---

# python-web-release

Procedures for `rules/web-python.md` §2, §4.3 and §5. `<app>` is the package name under
`src/`. CI steps that pipe one command into another
run with `shell: bash`; without pipefail a failed `pg_dump` exits 0 and leaves a useless file
that looks like a backup. On a person's machine,
`.aigenenv/scripts/back_up.py` does the piping, the same way in every shell.

## 1. Toolchain setup (rule §2)

### 1.1 Tailwind standalone CLI (Track B)

1. Pick a tagged v4 release of `tailwindlabs/tailwindcss`, never `latest`. Assets:
   `tailwindcss-linux-x64`, `tailwindcss-linux-arm64`, `tailwindcss-macos-arm64`,
   `tailwindcss-macos-x64`, `tailwindcss-windows-x64.exe`, and `sha256sums.txt`.
2. Download from `https://github.com/tailwindlabs/tailwindcss/releases/download/<tag>/<asset>`.
3. Compare its SHA-256 with the line in that release's `sha256sums.txt`. Record the tag
   and the SHA-256 in `DECISIONS.md` (skill `adr`).
4. Check: `tailwindcss --help` prints the release version.

### 1.2 htmx (Track B)

1. Take `dist/htmx.min.js` from the npm package `htmx.org` at an exact 2.x version (for
   example from `npm pack htmx.org@<version>`, or the release on GitHub).
2. Save it as `src/<app>/web/static/vendor/htmx.min.js`. The filename carries no version.
3. Record the version and its SHA-256 in `DECISIONS.md`.

### 1.3 PostgreSQL client (PostgreSQL projects)

`pg_dump`, `pg_restore` and `psql`, major version the same as the server's: a newer `pg_dump` writes
files the older server may refuse. Missing tools: skill `project-setup` §3. Check:
`uv run .aigenenv/scripts/back_up.py check`.

### 1.4 age (apps whose data users cannot recreate)

1. `age` on the human's machine, 1.4 or newer: a missing tool, skill `project-setup` §3. In
   CI, download a tagged release of `FiloSottile/age` and check its SHA-256 against
   `DECISIONS.md` before it runs.
2. Once, the human, in a terminal window opened in a folder outside the repository, such as
   `backup-keys/<project>` in their home folder:

   ```
   age-keygen -o backup-key.txt
   age-keygen -y -o backup-key.pub backup-key.txt
   ```

   `backup-key.txt` holds the private key: it stays on that machine with one offline copy,
   never in the repository, CI or the backup store. `backup-key.pub` is the public key: copy
   it to the repository's root and commit it. CI and every dump lock with that file.
3. Record in `DECISIONS.md` (skill `adr`) the release, its SHA-256, that the key is
   `backup-key.pub`, and where the offline copy is. Losing the private key makes every backup
   unreadable.

## 2. Stylesheet (Track B, rule §5.2)

`assets/app.css`, with `@source` paths relative to this file:

```css
@import "tailwindcss";
@source "../src/<app>/web/templates";

.htmx-indicator { opacity: 0; }
.htmx-request .htmx-indicator,
.htmx-request.htmx-indicator { opacity: 1; transition: opacity 200ms ease-in; }
```

The indicator rules replace the ones htmx would inject inline, which the CSP blocks.

```
tailwindcss -i assets/app.css -o src/<app>/web/static/app.css --minify
```

Commit the output with the template or `app.css` change that caused it.

## 3. Page head (Track B, rule §4.4)

Every page:

```html
<meta name="htmx-config" content='{"allowEval":false,"includeIndicatorStyles":false}'>
<script src="/static/vendor/htmx.min.js"></script>
<link rel="stylesheet" href="/static/app.css">
...
<body hx-headers='{"X-CSRF-Token": "{{ csrf_token }}"}'>
```

With this meta tag, htmx 2 runs under the rule's CSP with no violation and still sends
`hx-headers`. Without it, htmx injects an inline style and the browser reports a
`style-src` violation.

## 4. Request body limit (Track B, rule §4.1)

`src/<app>/web/body_limit.py`, a plain ASGI middleware. It counts bytes as they arrive,
with or without `Content-Length`, and answers 413 as soon as the count passes the limit:

```python
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_BODY_BYTES = 1_048_576


class _BodyTooLarge(Exception):
    pass


class BodySizeLimit:
    def __init__(self, app: ASGIApp, max_bytes: int = MAX_BODY_BYTES) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        for name, value in scope["headers"]:
            if name == b"content-length" and value.isdigit() and int(value) > self.max_bytes:
                await self._reject(send)
                return
        received = 0
        response_started = False

        async def counting_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise _BodyTooLarge
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, counting_receive, tracking_send)
        except _BodyTooLarge:
            if response_started:
                raise
            await self._reject(send)

    async def _reject(self, send: Send) -> None:
        await send({"type": "http.response.start", "status": 413,
                    "headers": [(b"content-type", b"text/plain"), (b"connection", b"close")]})
        await send({"type": "http.response.body", "body": b"Request body too large"})
```

Register it in `create_app` with `app.add_middleware(BodySizeLimit)`. A route the ADR
allows more passes its own `max_bytes` through a separate mount. The four tests of rule
§6 run against Uvicorn as well as `TestClient`; `http.client` sends an iterable body in
chunks, without `Content-Length`.

## 5. Image (rule §5.1, §5.2)

```dockerfile
FROM python:<minor from .python-version>-slim@sha256:<digest>
COPY --from=ghcr.io/astral-sh/uv:<uv version>@sha256:<digest> /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY . .
RUN uv sync --locked --no-dev
RUN useradd --create-home --uid 10001 app && mkdir -p /data && chown app /data
USER app
ENV PATH="/app/.venv/bin:$PATH" DATA_DIR=/data
CMD ["sh", "-c", "python -m <app>.adapters.migrate && <start command>"]
```

- Find a digest with `docker buildx imagetools inspect <image>:<tag>`. Without Docker, for an
  image on Docker Hub: open
  `https://hub.docker.com/v2/repositories/library/<image>/tags/<tag>`; the digest is the
  outermost `digest`, not one of those inside `images`.
- Start command, Track B:
  `uvicorn <app>.main:create_app --factory --host 0.0.0.0 --port $PORT --forwarded-allow-ips '*'`
- Start command, Track A:
  `streamlit run src/<app>/streamlit_app.py --server.headless true --server.address 0.0.0.0 --server.port $PORT`
- `docker build -t <app>:<version> .`

### Client address behind Render (Track B, rule §4.4)

- `--forwarded-allow-ips '*'` lets the `https` scheme reach `Secure` cookies and
  `url_for`. The container is reachable only through Render's proxy, whose addresses
  Render does not publish.
- With `'*'`, Uvicorn takes the client address from the left end of `X-Forwarded-For`,
  which the client can write, and Render keeps a client-sent `X-Forwarded-For`. The
  sign-in counters therefore MUST NOT use `request.client`. One function in `web/` reads
  the address from the header named in `Settings`, `true-client-ip` on Render, set by the
  CDN in front of it.
- Walking skeleton check: wrong-password sign-ins from two networks show two addresses;
  sign-ins carrying a made-up `X-Forwarded-For` and a made-up `True-Client-IP` do not
  change the counted address. If either fails, stop: no header is trusted, and the human
  decides.

## 6. Smoke test (rule §5.3)

1. Start the image with `-e PORT=8000`, a fresh temp dir mounted as `DATA_DIR`, a new
   SQLite file (or the CI service container's empty database) and placeholder secrets.
2. Poll health every second, up to 60 s: Track B `GET /healthz`; Track A
   `GET /_stcore/health`, which answers `ok` with 200 when ready and 503 otherwise.
3. `GET /` within 10 s.
4. Track B: every header of rule §4.4 with its required value. Track A: query the database
   for its Alembic revision and compare with `alembic heads`.
5. `docker stop` within 10 s. Any timeout fails the test.

## 7. Test configuration

```toml
[tool.pytest.ini_options]
markers = ["integration: needs network or an external system"]
addopts = "-m 'not integration'"
```

Track A page test:

```python
from streamlit.testing.v1 import AppTest


def page(service, user):
    import streamlit as st          # imports inside: only the source is run
    from <app>.ui.pages import orders
    orders.render(service, user)


def test_orders_page():
    at = AppTest.from_function(page, args=(FakeOrderService(), "user@example.com"))
    at.run(timeout=10)
    assert not at.exception
```

Objects passed through `args` and `kwargs` reach the function as they are; nothing else
from the test module does.

## 8. CI (rule §5.5)

Every `uses:` is pinned to a full commit SHA. Steps that pipe use `shell: bash`, which on
GitHub runners runs with `-eo pipefail`; a step with no `shell:` runs without pipefail.

- Push / PR job, in order: `uv sync --locked` → Ruff → mypy → pytest → `alembic check` →
  fail if a file under `migrations/versions/` that exists on `main` was modified or
  deleted → PostgreSQL projects: a PostgreSQL service container, the adapter tests and
  `alembic upgrade head` against it → Track B: regenerate the stylesheet (§2) and
  `git diff --exit-code` → build the image → smoke test (§6).
- Tag job: all of the above → fail unless the tag equals `v` + `pyproject.toml` `version`
  → then one of two paths:
  - Nothing under `migrations/versions/` differs from the previous tag: call the deploy
    hook for the tagged commit, with `RENDER_DEPLOY_HOOK_URL` set on this step only:
    `curl -fsS -X POST "$RENDER_DEPLOY_HOOK_URL&ref=$GITHUB_SHA"`. 200 means the deploy
    started. Then §12.
  - Something differs: end the job without calling the hook, and say that the release
    needs §9.
- The deploy hook URL is a secret: anyone holding it can deploy.

## 9. Deploy carrying a migration (rule §4.3, §5.4)

PostgreSQL. On SQLite, `adapters/migrate.py` backs the file up itself at start.

Render refuses a deploy hook call while a service is suspended (409), and does not
document which commit it builds on resume. So the human migrates the database first,
while nothing runs; after that, any older commit Render starts finds a revision it does
not know and refuses to start (rule §4.3).

The human runs these in their own terminal window, in the repository, at the tag. Each line
that needs a database asks for its URL without showing it: `DATABASE_URL` is the database
owner's **direct** (not pooled) Neon URL, and `RESTORE_URL` the empty database's. They are
typed there only, never into this chat, a file or a command.

1. `git checkout v<version>` and `uv sync --locked`.
2. Suspend the service on Render, and stop anything else that writes to the database.
   Check that the site no longer answers.
3. Compare the versions, then dump into an encrypted file; no unencrypted file is written:

   ```
   uv run .aigenenv/scripts/back_up.py check
   uv run .aigenenv/scripts/back_up.py dump backup-v<version>.dump.age --key backup-key.pub
   ```

   `DIFF` means the PostgreSQL tools on this machine are another major version than the
   server: stop, and install the server's (manual 09).
4. Restore into an empty database (a new database in the Neon project, or a local PostgreSQL
   of the server's major version). It refuses a database that
   holds a table:

   ```
   uv run .aigenenv/scripts/back_up.py restore backup-v<version>.dump.age --key <path of backup-key.txt>
   ```

   Anything but `OK` stops the release: resume the service; it comes back on the old version
   with the database unchanged.
5. Migrate production: `uv run .aigenenv/scripts/run_with_secret.py DATABASE_URL uv run python -m <app>.adapters.migrate`.
   On failure, compare the revision that
   `uv run .aigenenv/scripts/run_with_secret.py DATABASE_URL uv run alembic current` prints
   with the previous head. Unchanged: resume and report. Changed: stop; restoring the dump is
   the human's decision (§11).
6. Resume the service on Render.
7. Deploy the tagged commit on Render: the service's Deploys page, Manual Deploy → Deploy a
   specific commit, with the tagged commit's SHA. It needs the service resumed.
8. §12.
9. Keep only the encrypted dump, under the retention in `DECISIONS.md`. Delete the
   restore-test database or branch.

## 10. Scheduled backup (rule §4.3)

Only for an app holding data its users cannot recreate.

- PostgreSQL: a GitHub Actions workflow on a `schedule`. Install the PostgreSQL client of
  the server's major version. `BACKUP_DATABASE_URL`, the direct URL, is set on the backup
  job's environment only.
- CI holds only the public key, so it checks the dump before encrypting it. In the same
  job, with `shell: bash`:
  1. `pg_dump --format=custom --no-owner "$BACKUP_DATABASE_URL" > "$RUNNER_TEMP/db.dump"`
  2. `pg_restore --no-owner --no-acl --exit-on-error` of that file into a PostgreSQL service
     container; fail unless its `alembic_version` equals production's and every table the
     models define exists.
  3. `age -R backup-key.pub -o "$RUNNER_TEMP/db.dump.age" "$RUNNER_TEMP/db.dump"`, then
     upload `db.dump.age` to the store the ADR names.
  4. Delete `$RUNNER_TEMP/db.dump` in a step with `if: always()`.
- Failure notifications for a scheduled workflow go to the person who last changed its
  `cron` line, or who last re-enabled it. That person is the human who must receive them;
  record who in `DECISIONS.md`.
- In a public repository, GitHub disables scheduled workflows after 60 days without
  repository activity, and a disabled workflow sends no failure notice. Keep the backup
  workflow in a private repository, or record in `DECISIONS.md` that the human checks the
  store for a recent dump at an interval no longer than the acceptable data loss. A commit
  or API call made only to keep the schedule alive is PROHIBITED, as any artificial
  activity is.
- SQLite on a VM disk: CI cannot reach it. The method is an ADR.
- Once, before the app holds real data: make a run fail on purpose and confirm the
  notification arrives; restore an encrypted dump end to end with the private key.

## 11. Rollback (rule §5.4)

1. Check whether `migrations/versions/` changed between the previous tag and the deployed
   one.
2. No change: deploy the previous tag's commit as in §9 step 7.
3. Changed: do not redeploy yet; the old code refuses to start on the new revision. Decide
   with the human: fix forward with a new revision, or restore the pre-deploy dump and
   then redeploy the previous tag. Restoring discards every write since the dump. Before
   choosing it, dump the current database, state what the restore would lose, and get the
   human's explicit approval of that loss.
4. §12.

## 12. Post-deploy checks (rule §5.4, §5.5)

Allow two minutes for a cold start, then:

1. Track B: `/healthz` answers 200 with the tag's version and the DB revision at head.
   Track A: the human confirms on the Render dashboard that the live deploy is the tagged
   commit.
2. `/` answers 200.
3. The human signs in and opens one page that reads data. CI runs 1 and 2 only.

A failed check stops everything: report it with the rollback options of §11. No retry and
no redeploy.
