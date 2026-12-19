# Architecture and module development

Use the [README](../README.md) to run the project. To trace a request through the source, start with the [repository layout](#repository-layout), follow the [startup sequence](#application-startup), then walk through [user creation](#creating-a-user) or [authentication](#authentication-and-session-lifecycle).

## Architecture

This project is a **modular monolith**. A single FastAPI application serves all feature modules, shares one PostgreSQL database, and deploys as a single unit.

**Start every new feature module from the [default module template](../src/modules/template/).** Copy the package, rename it for the feature, and adapt the layers to the use case.

| Design principle | How the codebase applies it |
| --- | --- |
| Modular organization | Each feature owns a package under `src/modules/`. Start in [User](../src/modules/user/) when changing user management. |
| Layered architecture | Route handlers handle HTTP, services enforce business rules, and repositories encapsulate data access. Pydantic schemas define request and response contracts. |
| Dependency injection | FastAPI resolves dependencies at the HTTP boundary. The router passes a repository to the service through its constructor. |

The project borrows separation of concerns from Clean Architecture. It stops short of full dependency inversion. Services use concrete repositories and SQLAlchemy models directly, so the business logic still depends on the persistence layer.

The [User module](../src/modules/user/) demonstrates all four parts of the template. [Auth](../src/modules/auth/) reuses `UserService` and `UserRepository` and provides its own authentication dependencies, password hashing, and token management. [Health](../src/modules/health/) only needs a router for its liveness and readiness probes.

## Repository layout

The tree shows the files that drive the application. Package markers and generated files are omitted.

```text
.
├── main.py                         Uvicorn entry point
├── src/
│   ├── app.py                      Application factory, lifespan and exception handlers
│   ├── core/                       Configuration and HTTP policies
│   │   ├── config.py               Parse environment variables and build the database URL
│   │   ├── cors.py                 Configure allowed origins, methods and headers
│   │   └── rate_limit.py           Count requests per client IP and worker
│   ├── db/                         Database maintenance commands
│   │   ├── migrations/
│   │   │   ├── 001_init.sql
│   │   │   ├── 002_create_roles.sql
│   │   │   ├── 003_user_auth.sql
│   │   │   ├── 004_refresh_sessions.sql
│   │   │   └── runner.py           Verify migration history and apply pending SQL
│   │   ├── seed.py                 Run seed functions in one transaction
│   │   └── seeds/user_seed.py      Create the admin and sample members
│   ├── infrastructure/database/    Database access at runtime
│   │   ├── base.py                 SQLAlchemy declarative base for mapped classes
│   │   ├── engine.py               Shared async engine and connection pool
│   │   ├── session.py              Session factory and transaction dependency
│   │   └── models/
│   │       ├── user.py             Account and role reference
│   │       ├── role.py             Role names
│   │       └── refresh_session.py  Current token hash and session expiry
│   └── modules/
│       ├── auth/
│       │   ├── router.py           Registration, login, refresh, logout and profile
│       │   ├── dependencies.py     Resolve the current user and enforce admin access
│       │   ├── security.py         Hash passwords and issue or verify access tokens
│       │   └── tokens.py           Create, rotate and revoke refresh sessions
│       ├── user/
│       │   ├── router.py           Bind HTTP routes and construct UserService
│       │   ├── schemas.py          Validate input and select public response fields
│       │   ├── service.py          Enforce account rules
│       │   └── repository.py       Query users and flush writes
│       ├── health/router.py        Liveness and database readiness probes
│       └── template/               Starting point for new modules (unregistered)
├── tests/                          HTTP, transaction and migration tests
├── pyproject.toml                  Dependencies and tool configuration
├── uv.lock                         Resolved dependency versions
├── Dockerfile                      Build the API image
├── docker-compose.dev.yml          API with reload and a PostgreSQL service
├── docker-compose.yml              API connected to an external database
└── .github/workflows/ci.yml        Check, build and test on GitHub Actions
```

### Where a database change belongs

Use [src/db](../src/db/) to change the database schema or populate records. Use [src/infrastructure/database](../src/infrastructure/database/) to map those tables and manage connections while the API runs. A feature's repository owns its queries.

For example, adding an editable field to a user requires a new SQL migration, a matching column on the `User` model, validation in `UserUpdate`, and an assignment in `UserService.update()`. Add the field to `UserResponse` only if clients should see it. The existing repository can save the updated model without a new query method.

## Routers and controllers

If you are familiar with NestJS, start with the [User router](../src/modules/user/router.py). FastAPI separates route registration from request handling. An `APIRouter` groups routes and their shared configuration. Endpoint functions perform the work of controller methods.

| NestJS | FastAPI equivalent in User | Responsibility |
| --- | --- | --- |
| `@Controller('users')` | `APIRouter(prefix="/users")` | Define a shared path prefix. |
| `@Get(':id')` | `@router.get("/{user_id}")` | Map an HTTP method and path to a handler. |
| Controller method | `get_user()` | Accept validated arguments, call the service, and return the result. |

Keep the router and its handlers in `router.py`. A separate `controller.py` would duplicate the call to the service.

## Application startup

```mermaid
flowchart TD
    Dev["Development Compose"] --> DB["Wait for PostgreSQL"]
    DB --> SQL["Apply pending SQL migrations"]
    SQL --> Entry["main.py"]
    Local["uv run main.py"] --> Entry
    External["API-only Compose"] --> Entry
    Entry --> Server["Uvicorn"]
    Server --> Factory["src.app.create_app()"]
    Factory --> App["Register middleware, routes and exception handlers"]
    App --> Serve["Serve HTTP requests"]
    Serve -->|Shutdown| Dispose["lifespan() disposes the engine"]
```

Only [development Compose](../docker-compose.dev.yml) runs migrations automatically. When running with uv or API-only Compose, apply migrations before starting the server. Seeding is a separate, explicit command in every mode.

1. Run `uv run main.py`. The [entry point](../main.py) reads the host, port, and reload settings from [core/config.py](../src/core/config.py) and starts Uvicorn with `src.app:create_app` as the application factory.
2. [create_app()](../src/app.py) creates the FastAPI instance and registers CORS middleware, routers, and exception handlers. On shutdown, the lifespan handler disposes of the database engine's connection pool.
3. The Auth and User routers share the `/api/v1` prefix and a rate-limiting dependency. The Health router exposes `/health` and `/health/ready` separately. Swagger UI is available at `/docs`.

## Request lifecycle

### Creating a user

The diagram follows an authenticated administrator creating a member. The authentication dependency and the user repository share one database session for this request.

```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI
    participant Auth as Auth dependencies
    participant Service as UserService
    participant Repo as UserRepository
    participant DB as PostgreSQL
    Client->>API: POST /api/v1/users
    API->>API: Check rate limit
    API->>Auth: require_admin via get_current_user
    Auth->>Repo: get(user_id) from access token
    Repo->>DB: SELECT caller
    DB-->>Auth: Account and current role via repository
    Auth-->>API: Admin authorized
    API->>Service: create(validated UserCreate)
    Service->>Repo: save(User)
    Repo->>DB: INSERT via flush()
    alt Unique email
        DB-->>Repo: Generated ID
        Repo-->>Service: User
        Service-->>API: User
        API->>DB: Commit through get_session()
        API-->>Client: 201 UserResponse
    else Email already exists
        DB-->>Repo: Unique constraint violation
        Repo-->>API: EmailAlreadyExists via service
        API->>DB: Roll back transaction
        API-->>Client: 409 Conflict
    end
```

FastAPI combines the prefix supplied to `include_router()`, the router prefix, and the path declared by the endpoint decorator.

```text
src/app.py                 prefix="/api/v1"
modules/user/router.py     prefix="/users"
create_user()              @router.post("")
                           POST /api/v1/users
```

1. [CORS middleware](../src/core/cors.py) handles cross-origin requests. For the POST request, [RateLimiter.check](../src/core/rate_limit.py) enforces the per-IP limit. [get_current_user](../src/modules/auth/dependencies.py) validates the access token and loads the account from PostgreSQL. `require_admin` checks the account's current role.
2. FastAPI validates the request body against [UserCreate](../src/modules/user/schemas.py). In [router.py](../src/modules/user/router.py), `get_user_service(session)` constructs `UserService(UserRepository(session))`.
3. [UserService.create](../src/modules/user/service.py) normalizes the email address, hashes the password, and assigns the `member` role.
4. [UserRepository.save](../src/modules/user/repository.py) adds the ORM instance to the session and calls `flush()` to obtain the generated ID. [UserResponse](../src/modules/user/schemas.py) limits the response to public fields.
5. The [get_session dependency](../src/infrastructure/database/session.py) commits the transaction before FastAPI sends `201 Created`. If the email violates the unique constraint, the repository raises `EmailAlreadyExists`. The transaction rolls back, and the handler in `app.py` returns `409 Conflict`.

### Transaction boundaries

Pass the same session to every repository participating in a request. Use `flush()` when you need database-generated values. Leave the commit to `get_session` so all writes succeed or fail together.

**Raise an exception when a write must roll back.** Returning a `JSONResponse` with an error status still counts as normal completion of the transaction context.

### Where errors become HTTP responses

| Outcome | Where to look |
| --- | --- |
| 401 or 403 | [Auth dependencies](../src/modules/auth/dependencies.py) reject an invalid account or an insufficient role. The User service also raises `ProtectedAdmin` for protected account changes. |
| 404 or 409 | The User service raises `UserNotFound` or the service or repository raises `EmailAlreadyExists`. [Application handlers](../src/app.py) translate these exceptions into JSON responses. |
| 422 | FastAPI returns request validation errors from the [Pydantic schemas](../src/modules/user/schemas.py) before invoking the endpoint function. |
| 429 | [RateLimiter.consume()](../src/core/rate_limit.py) raises an HTTP exception with a `Retry-After` header. |
| 503 | [ready()](../src/modules/health/router.py) executes `SELECT 1` with a two-second timeout. The liveness handler `health()` runs independently of PostgreSQL. |

## Authentication and session lifecycle

Start in [auth/router.py](../src/modules/auth/router.py). All paths in this table are relative to `/api/v1/auth`.

| Route | Calls and state changes |
| --- | --- |
| `POST /register` | `register()` calls the same `UserService.create()` as the admin endpoint. Both create a member. Public registration bypasses the User router's admin dependency. |
| `POST /login` | `login()` reads the email from the form's `username` field, looks up the user, and verifies the password in a thread pool. On success, `start_session()` creates a refresh session and `rotate()` returns the first token pair. |
| `GET /me` | `CurrentUser` resolves `get_current_user()`. It validates the bearer token with `read_token()`, loads the account by ID, and returns its public fields. |
| `POST /refresh` | `consume_token()` validates the refresh token and locks the matching session row. If its hash matches, `rotate()` stores a new hash and returns a new token pair. The original session expiry stays fixed. |
| `POST /logout` | `consume_token(..., logout=True)` deletes the matching refresh session. The endpoint returns 204. An existing access token can remain valid until it expires. |

The [token code](../src/modules/auth/tokens.py) stores only the current refresh token hash. If an older, validly signed token is replayed while its session is active, the server deletes that session. The refresh handler deliberately **returns** a 401 response so the deletion commits. Raising an exception at that point would roll back the revocation. See [the replay and logout test](../tests/test_platform.py).

## Create a module from the template

The following example adds a Product module. The template implements a lookup by ID against the existing `roles` table. Its router is intentionally absent from the application and the OpenAPI schema.

### 1. Copy the package

Run this PowerShell command from the repository root. The destination directory must not already exist.

```powershell
Copy-Item -Recurse src/modules/template src/modules/product
```

### 2. Adapt the copied files

| File | Changes for Product |
| --- | --- |
| [schemas.py](../src/modules/template/schemas.py) | Rename `TemplateResponse` to `ProductResponse`. Select the fields clients may read. Add separate request schemas for create and update operations as needed. |
| [repository.py](../src/modules/template/repository.py) | Replace `Role` with the `Product` ORM model, rename the repository, and implement product queries. |
| [service.py](../src/modules/template/service.py) | Rename the service and exception to `ProductService` and `ProductNotFound`. Update the model types and implement product-specific rules. |
| [router.py](../src/modules/template/router.py) | Update imports, dependency providers, handler names, return types, and OpenAPI tags. Set the prefix to `/products`. The template requires an administrator by default. Review access requirements for each endpoint. |

If the feature needs a new table, define its ORM model in [infrastructure/database/models](../src/infrastructure/database/models/), export it from `models/__init__.py`, and add the next numbered SQL migration to [db/migrations](../src/db/migrations/). Place optional seed data in [db/seeds](../src/db/seeds/). Follow the [migration and seeding instructions](../README.md#sql-migrations-and-seed-data) before testing the endpoint.

### 3. Register the router and exception handler

Add these imports to [src/app.py](../src/app.py).

```python
from src.modules.product.router import router as product_router
from src.modules.product.service import ProductNotFound
```

Inside `create_app()`, extend the existing router loop to apply the API prefix and rate limit to Product. Register the exception handler before `return app`.

```python
for router in (auth_router, user_router, product_router):
    app.include_router(router, prefix="/api/v1", dependencies=[Depends(limiter.check)])


@app.exception_handler(ProductNotFound)
async def product_not_found(request: Request, exc: ProductNotFound) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": "Product not found"})
```

### 4. Verify the endpoint

Open [Swagger UI](http://127.0.0.1:8000/docs) and exercise `GET /api/v1/products/{item_id}`. Use [the User tests](../tests/test_users.py) and [the Auth tests](../tests/test_auth.py) as examples. Cover successful retrieval, missing credentials, insufficient permissions, and a missing record.

```sh
uv run pytest -q
uv run ruff check
uv run ruff format --check
```

## Split a layer into a package

Start with one file per layer. **When a layer contains multiple services or repositories with distinct responsibilities, replace its file with a package of the same name.** For example, move `service.py` into `service/` and split the implementation by feature. If three services share one repository, keep `repository.py` as a single file.

The following example shows how an Event module could organize registration and waitlist management.

```text
src/modules/event/
├── __init__.py
├── router.py
├── schemas.py
├── service/
│   ├── __init__.py
│   ├── event.py
│   └── registration/
│       ├── __init__.py
│       ├── enrollment.py
│       └── waitlist.py
└── repository/
    ├── __init__.py
    ├── event.py
    └── registration/
        ├── __init__.py
        ├── attendee.py
        └── waitlist.py
```

When a member registers, `EnrollmentService` in `service/registration/enrollment.py` checks the remaining capacity. It calls `AttendeeRepository` to confirm a place or `WaitlistRepository` to add the member to the waiting list. Both repositories share the request's database session.

- Name files and subpackages after the responsibilities they own. Add a subpackage when several files belong to the same feature.
- Remove the original file after moving its contents. Update imports or re-export classes from `service/__init__.py` to preserve existing import paths. Apply the same convention to `repository/`.
- Split `schemas.py` and `router.py` independently as they grow. For a router package, define the module's top-level router in `router/__init__.py` and attach each child router with `include_router()`. This keeps a single registration point in `src/app.py`.
