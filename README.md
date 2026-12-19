# GDGoC DUT FastAPI Boilerplate

A GitHub project template for building a modular FastAPI backend with Python 3.13, uv, SQLAlchemy Async, and PostgreSQL 17. The sample application includes user management, JWT authentication, role checks, SQL migrations, and integration tests.

**Use this as a starting point.** The sample roles, public registration policy, seed accounts, and deployment settings are examples. Review [what to customize](#what-to-customize) before deploying your own application.

[Use this template](https://github.com/dscdut/python-fastapi-boilerplate/generate) · [Codebase guide](docs/codebase.md) · [Module template](src/modules/template/)

## Quick start

Run commands from the repository root. The Docker workflow requires Docker with Compose v2.20.2 or later. To run the API directly on your machine, install uv as well.

### 1. Configure the environment

Copy [`.env.example`](.env.example) to `.env` if the file does not already exist. Use `Copy-Item .env.example .env` in PowerShell or `cp .env.example .env` in a POSIX shell.

| Variable | What to set |
| --- | --- |
| `POSTGRES_PASSWORD` | Choose a password before starting PostgreSQL for the first time. Changing this value later does not update an existing database volume. |
| `JWT_SECRET` | Generate a separate signing secret for each environment. Use `openssl rand -hex 32` or `uv run python -c "import secrets; print(secrets.token_hex(32))"`. |
| `SEED_ADMIN_PASSWORD` | Set a separate password of 12–128 characters if you plan to run the development seed. |
| `CORS_ORIGINS` | Supply a JSON array of frontend origins, for example `["http://localhost:5173"]`. Include the scheme and port. Use `[]` to disable cross-origin access. |

Keep `.env` local. Only commit placeholder values in `.env.example`.

### 2. Start the development stack

The [development Compose file](docker-compose.dev.yml) starts PostgreSQL, waits for it to accept connections, runs pending migrations, and starts the API with automatic reload. The second command creates the example accounts.

```sh
docker compose -f docker-compose.dev.yml up -d --build --wait
docker compose -f docker-compose.dev.yml run --rm -e SEED_ADMIN_PASSWORD api python -m src.db.seed
```

Check [readiness](http://127.0.0.1:8000/health/ready) and open [Swagger UI](http://127.0.0.1:8000/docs). PostgreSQL is available on the host at `127.0.0.1:55432` by default.

Run `docker compose -f docker-compose.dev.yml stop` to stop the stack and retain the database volume.

### 3. Try an authenticated request

1. Open **Authorize** in Swagger UI. Enter `admin@gdgoc-dut.dev` as the username and your `SEED_ADMIN_PASSWORD` as the password. Leave the client ID and client secret blank.
2. Select **Authorize**, close the dialog, and run `GET /api/v1/auth/me`. The response should include `"role": "admin"`.
3. Run `POST /api/v1/users` with the example body below. Replace the password before submitting it.

```json
{
  "name": "Minh",
  "email": "minh@example.com",
  "password": "replace-with-a-private-password"
}
```

Use the returned ID to try `GET`, `PATCH`, and `DELETE` on `/api/v1/users/{user_id}`. For example, send `{"name":"Minh Anh"}` to update the name. A duplicate email returns 409. Invalid input returns 422.

## Alternative run modes

### Run Python locally with uv

Stop the Docker API first if it already occupies port 8000. The following commands run only PostgreSQL in Docker. If you already have a development database, configure `POSTGRES_*` and skip the Compose command.

```sh
uv sync --locked
docker compose -f docker-compose.dev.yml up -d --wait db
uv run python -m src.db.migrations.runner
uv run python -m src.db.seed
uv run main.py
```

Press Ctrl+C to stop Uvicorn. Run `docker compose -f docker-compose.dev.yml stop db` to stop the development database.

### Run the API container with an external database

The [default Compose file](docker-compose.yml) runs only the API with reload disabled. Configure `POSTGRES_*` for a database reachable from the container. On Docker Desktop, use `host.docker.internal` for a database running on the host. Apply migrations separately before starting the API.

```sh
docker compose build api
docker compose run --rm api python -m src.db.migrations.runner
docker compose up -d --wait
```

## API reference

All routes below use the `/api/v1` prefix. See [Swagger UI](http://127.0.0.1:8000/docs) for request and response schemas.

| Endpoint | Behavior |
| --- | --- |
| `POST /auth/register` | Public registration. Accepts name, email, and a 10–128 character password. Creates a member. |
| `POST /auth/login` | Accepts form fields `username` (email) and `password`. Returns a token pair. |
| `GET /auth/me` | Returns the account associated with the bearer token. |
| `POST /auth/refresh` | Exchanges a refresh token for a new pair. |
| `POST /auth/logout` | Revokes the refresh session and returns 204. |
| `POST /users` | Creates a member and returns 201. Requires an administrator. |
| `GET /users?offset=0&limit=20` | Lists users in ascending ID order, up to 100 per page. Requires an administrator. |
| `GET /users/{user_id}` | Retrieves a user. Requires an administrator. |
| `PATCH /users/{user_id}` | Updates a name or email. Admin email addresses are protected. Requires an administrator. |
| `DELETE /users/{user_id}` | Deletes a user and returns 204. Admin accounts are protected. Requires an administrator. |

Send the access token in `Authorization: Bearer <access_token>`. For refresh and logout, send `{"refresh_token":"..."}` as JSON. After a successful refresh, replace **both** tokens. Serialize refresh attempts on the client because replaying a rotated token revokes its session.

## SQL migrations and seed data

The [migration runner](src/db/migrations/runner.py) applies numbered SQL files in order. The first four migrations create users, roles, authentication fields, and refresh sessions. The `_migrations` table records each version, checksum, and application time.

1. Add the next numbered file to [src/db/migrations](src/db/migrations/), for example `005_create_products.sql`. Leave transaction control to the runner. Each file runs in its own transaction.
2. Update the corresponding [SQLAlchemy models](src/infrastructure/database/models/) and export new models from [models/__init__.py](src/infrastructure/database/models/__init__.py).
3. Run `uv run python -m src.db.migrations.runner` or `docker compose -f docker-compose.dev.yml exec api python -m src.db.migrations.runner`.

If a migration fails, the runner rolls back that file and stops. Previously applied files are skipped on subsequent runs. Preserve their names, order, and contents. Add a new migration for further changes.

Add optional seed functions under [src/db/seeds](src/db/seeds/) and call them in dependency order from [seed.py](src/db/seed.py). Rerunning the seed preserves the existing admin password. The two example members have no passwords and cannot sign in.

## What to customize

- **Project identity.** Update the package name in [pyproject.toml](pyproject.toml), the API title in [src/app.py](src/app.py), and this README. Run `uv lock` after changing package metadata.
- **Business rules.** Review public registration, the reserved admin email in [security.py](src/modules/auth/security.py), role checks, and sample records. Start each new module from [the module template](src/modules/template/). Follow the [architecture and request walkthrough](docs/codebase.md).
- **Session policy.** Access tokens last 30 minutes. Each login starts a separate refresh session lasting seven days by default (`REFRESH_TOKEN_DAYS`). Logout revokes refresh access. An issued access token remains valid until expiry. Discard both tokens on logout.
- **Rate limits.** Auth and User routes share a per-IP limit of 120 requests per minute (`RATE_LIMIT_PER_MINUTE`). Login, registration, and refresh each have an additional limit of 10 per minute (`AUTH_LIMIT_PER_MINUTE`). Respect `Retry-After` on HTTP 429. Counters reset on restart and are local to each worker. Use a shared store for a deployment-wide limit.
- **Deployment.** Set explicit frontend origins, database credentials, and signing keys for each environment. Use `GET /health` for liveness and `GET /health/ready` for database readiness. Both routes are outside the API prefix and rate limits.

## Tests and code quality

Run these checks with uv and a development PostgreSQL instance. Database tests use isolated schemas and roll back their changes. The test account needs permission to create schemas.

```sh
uv run pytest -q
uv run ruff check
uv run ruff format --check
```

The [CI workflow](.github/workflows/ci.yml) runs lint and formatting checks, builds the development stack, checks readiness, and runs the test suite.
