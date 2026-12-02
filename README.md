# Assignment 14 – BREAD Calculations, JWT Security & Playwright E2E

FastAPI application where logged-in users manage their own calculations with full
**BREAD** (Browse, Read, Edit, Add, Delete), secured with JWT. It includes an HTML
front-end with client-side validation, unit / integration / Playwright E2E tests, and a
GitHub Actions pipeline that scans the image with Trivy and pushes it to Docker Hub.

- **Docker Hub:** https://hub.docker.com/r/jing212/assignment14-is601
- **GitHub Repo:** https://github.com/Jing212/assignment14-IS601

## BREAD Endpoints

All endpoints require `Authorization: Bearer <access_token>` and only touch the
current user's calculations.

| Operation | Endpoint | Notes |
| --- | --- | --- |
| Browse | `GET /calculations` | All calculations of the logged-in user |
| Read | `GET /calculations/{id}` | 400 for an invalid UUID, 404 if not found / not yours |
| Edit | `PUT /calculations/{id}` | Updates inputs and recomputes the result |
| Add | `POST /calculations` | `{"type": "addition", "inputs": [10, 5]}` |
| Delete | `DELETE /calculations/{id}` | 204 on success, 404 if not found / not yours |

Supported operations: addition, subtraction, multiplication, division (division by zero is rejected).

Auth endpoints: `POST /auth/register`, `POST /auth/login` (returns a JWT). Health check: `GET /health`.

## Front-End

| Page | URL |
| --- | --- |
| Register | http://localhost:8000/register |
| Login | http://localhost:8000/login |
| Dashboard (Browse / Add / Delete) | http://localhost:8000/dashboard |
| View a calculation (Read) | `/dashboard/view/{id}` |
| Edit a calculation | `/dashboard/edit/{id}` |
| API docs (Swagger) | http://localhost:8000/docs |
| pgAdmin | http://localhost:5050 |

Client-side validation: at least two numeric inputs (comma-separated), valid operation
type, no division by zero, plus email format / password strength on registration.
The JWT is stored in `localStorage`; missing or expired tokens redirect to `/login`.

## Run the Application

Requirements: Docker Desktop.

```bash
docker compose up --build
```

Run without Docker for the app itself:

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
docker compose up -d db          # PostgreSQL only
uvicorn app.main:app --reload
```

## Run the Tests

Start PostgreSQL first (`docker compose up -d db`), then:

```bash
playwright install chromium      # one-time browser download

pytest tests/unit -v --no-cov                    # unit tests
pytest tests/integration -v --no-cov             # integration tests
pytest tests/e2e/test_bread_ui.py -v --no-cov    # Playwright BREAD E2E tests
pytest                                           # everything, with coverage
```

> The test session drops and recreates the database tables, so data in your local
> database is removed. Afterwards run `docker compose restart web`.

### Playwright E2E cases (`tests/e2e/test_bread_ui.py`)

| Type | Scenario | Expected result |
| --- | --- | --- |
| Positive | Add `10, 5` addition | Success message with 15; row appears in history |
| Positive | Open View for a calculation | Details page shows the result |
| Positive | Edit inputs to `20, 30` | Change persists; result is 50 |
| Positive | Delete a calculation | Row is removed from the list |
| Negative | Add with non-numeric input (`abc`) | Error "at least two valid numbers" |
| Negative | Divide by zero | Error shown, nothing created |
| Negative | Open `/dashboard` without a token | Redirected to `/login` |
| Negative | `GET /calculations` without a token | 401 |
| Negative | Another user reads / deletes my calculation | 404 |

## CI/CD Pipeline

Defined in `.github/workflows/test.yml`, runs on every push / PR to `main`:

1. **test** – PostgreSQL service, installs dependencies and Playwright, runs unit, integration and E2E tests.
2. **security** – builds the image and scans it with Trivy (fails on fixable HIGH/CRITICAL).
3. **deploy** (only on `main`) – builds a multi-arch image and pushes `latest` and the commit SHA to Docker Hub.

Required secrets in the repo's `production` environment (Settings → Environments):
`DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (Read & Write access token).

```bash
docker pull jing212/assignment14-is601:latest
```

## Project Structure

```
app/            FastAPI app (routes, auth/JWT, models, schemas, operations)
templates/      HTML pages (login, register, dashboard, view, edit)
tests/          unit, integration and e2e (Playwright) tests
docs/           screenshots and course notes
Dockerfile      Production image
docker-compose.yml
```

## Screenshots

### GitHub Actions
![GitHub Actions success](docs/github-actions.png)

### Docker Hub
![Docker Hub push](docs/docker-hub.png)

### BREAD in the front-end
![Browse and Add](docs/bread-browse-add.png)
![Read](docs/bread-read.png)
![Edit](docs/bread-edit.png)
![Delete](docs/bread-delete.png)

### Playwright tests passing
![Playwright tests](docs/playwright-tests.png)

## Reflection

See [REFLECTION.md](REFLECTION.md).
