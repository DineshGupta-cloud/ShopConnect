# Local development guide (Windows)

This guide is for testing ShopConnect on a Windows PC before any cloud deployment.

## Recommended: Docker Desktop

1. Install Docker Desktop and start it.
2. Clone the repository and check out `feature/local-development-build`.
3. Copy `backend/.env.example` to `backend/.env` and `frontend/.env.example` to `frontend/.env`.
4. Run `docker compose up --build` from the repository root.
5. Open `http://localhost:5173`. The API health endpoint is `http://localhost:8000/api/v1/health/`.
6. OTP codes are printed by Django's console email backend. Use `docker compose logs -f backend` to read them.
7. Create an admin using `docker compose exec backend python manage.py createsuperuser`. Use your email as the username and choose a strong password. This account can sign in to the ShopConnect UI as ADMIN.

## Useful commands

- `docker compose ps` — service status
- `docker compose logs -f backend` — Django logs and local OTP messages
- `docker compose exec backend python manage.py check` — Django configuration check
- `docker compose exec backend python manage.py test` — backend tests
- `docker compose exec frontend npm run typecheck` — TypeScript check
- `docker compose exec frontend npm run lint` — frontend lint
- `docker compose exec frontend npm run build` — production frontend build
- `docker compose down` — stop containers, preserve MySQL data
- `docker compose down -v` — stop containers and delete local database volume (destructive)

## Native Windows development

The Django settings default to SQLite when `DB_ENGINE` is not set. Install Python 3.12, create a virtual environment in `backend`, install `requirements.txt`, copy `.env.example` to `.env`, run migrations and `python manage.py runserver`. In another terminal, install Node.js 22 in `frontend`, copy `.env.example` to `.env`, run `npm install` and `npm run dev`.

## Email

The example environment uses Django's console email backend. This is intentional for local OTP testing; it prints messages to the backend output and does not send real email. Production SMTP must be configured separately with a verified sender and credentials stored outside source control.

## Safety

Use synthetic test data. Do not use production customer data or commit `.env` files, API keys, database passwords, or Django secret keys.
