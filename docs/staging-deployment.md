# ShopConnect staging deployment

This is a disposable test environment. Do not use real customer data or production credentials.

## Deployment architecture

- Frontend: GitHub Pages, built and deployed by `.github/workflows/deploy-github-pages.yml`.
- Backend: Django REST API on Railway, deployed manually by `.github/workflows/staging-deploy.yml`.
- Database: Railway MySQL 8.4.
- Cache/queue: Railway Redis.

GitHub Actions builds and deploys the application; it is not a persistent application host. The Railway project hosts the API, database and Redis.

## One-time Railway setup

1. Create a Railway project and an environment named `staging`.
2. Add a MySQL service and a Redis service to the staging environment.
3. Add a service named exactly `shopconnect-api`; configure its source/root directory as the repository's `backend` directory.
4. Generate a public HTTPS domain for `shopconnect-api`.
5. Set these variables on `shopconnect-api` (use Railway's reference-variable picker for the MySQL and Redis service values):

| Variable | Value |
|---|---|
| `DJANGO_SECRET_KEY` | A unique long random secret |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | Railway API hostname, without scheme |
| `DJANGO_CORS_ALLOWED_ORIGINS` | `https://dineshgupta-cloud.github.io` |
| `DB_ENGINE` | `django.db.backends.mysql` |
| `DB_NAME` | MySQL service `MYSQLDATABASE` |
| `DB_USER` | MySQL service `MYSQLUSER` |
| `DB_PASSWORD` | MySQL service `MYSQLPASSWORD` |
| `DB_HOST` | MySQL service `MYSQLHOST` |
| `DB_PORT` | MySQL service `MYSQLPORT` |
| `REDIS_URL` | Redis service `REDIS_URL` |
| `EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` |
| `DEFAULT_FROM_EMAIL` | A verified sender address |
| `EMAIL_HOST` | Your SMTP host |
| `EMAIL_PORT` | Usually `587` |
| `EMAIL_HOST_USER` | Your SMTP username |
| `EMAIL_HOST_PASSWORD` | Your SMTP password |
| `EMAIL_USE_TLS` | `True` |

Do not use the local console email backend for browser-based OTP testing. Without SMTP, users will not receive OTP emails.

The Railway service uses `backend/railway.json`: it builds from `backend/Dockerfile`, runs database migrations on startup and exposes `/api/v1/health/`.

### Railway deployment token

Create a Railway project token scoped to this staging project. In GitHub, open **Settings → Secrets and variables → Actions → Secrets → New repository secret** and add:

- Name: `RAILWAY_TOKEN`
- Value: your Railway project token

Never commit or paste the token into chat.

## GitHub Pages frontend setup

The Pages workflow now attempts to enable GitHub Pages automatically using the repository's Actions workflow. It builds the frontend with the repository variable below.

Open **Settings → Secrets and variables → Actions → Variables → New repository variable**:

- Name: `VITE_API_BASE_URL`
- Value: `https://YOUR-RAILWAY-API-HOST/api/v1` (replace with the public Railway API URL and keep `/api/v1`)

The frontend URL is:

`https://dineshgupta-cloud.github.io/ShopConnect/`

After setting the variable, run **Actions → Deploy ShopConnect to GitHub Pages → Run workflow** once. Future frontend changes on `main` deploy automatically.

## Run the Railway deployment

1. Confirm Railway has the `staging` environment, MySQL, Redis and the `shopconnect-api` service.
2. Confirm the API service variables above are set and the public domain is generated.
3. Confirm GitHub repository secret `RAILWAY_TOKEN` exists.
4. Open **Actions → ShopConnect Staging Deployment → Run workflow**.
5. Keep `app_ref` as `main`, set `deploy_staging` to `true`, then run it.
6. Wait for both `validate` and `deploy-backend` to succeed.

The GitHub Pages frontend deploy is a separate workflow. Its API URL must be the same Railway host configured above.

## First browser smoke test

1. Open `https://YOUR-RAILWAY-API-HOST/api/v1/health/`; expect JSON with `status: ok`.
2. Register a shopkeeper using an email address you control.
3. Confirm the OTP arrives by email and verify it.
4. Submit shop details and confirm the shop is pending.
5. Create the first platform admin once: open the `shopconnect-api` service's Railway deployment shell/console and run `python manage.py createsuperuser`. Use a strong unique password. The account then signs in through the ShopConnect email OTP flow; do not expose an unauthenticated admin-creation endpoint.
6. Approve the shop as admin.
7. Sign in as the shopkeeper and invite a customer.
8. Sign in as the invited customer.

## Important limitations

- This staging deployment is for testing only. Use synthetic shop/customer data.
- Current frontend stages include authentication, shop registration, admin review and invitations. Catalogue and order screens should be tested only once those frontend features are implemented.
- The frontend keeps the access token in memory; a browser refresh signs the user out.
- Redis is provisioned for the queue/cache integration, but this deployment does not yet create a separate Celery worker service. Add a worker as a separate Railway service when background tasks are needed; this may require a paid Railway plan/service slot.
- CI passing does not prove SMTP or Railway runtime settings are correct.
- Do not expose Django admin or create a public test admin account with a weak password.
