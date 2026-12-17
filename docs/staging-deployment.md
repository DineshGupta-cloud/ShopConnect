# ShopConnect staging deployment

This is a disposable test environment. Do not use real customer data or production credentials.

## What GitHub Actions does

- `.github/workflows/ci.yml` runs backend tests against MySQL 8.4 and Redis, plus frontend type-check, lint and production build.
- `.github/workflows/staging-deploy.yml` validates the application on manual dispatch.
- When the workflow input `deploy_staging` is enabled, it deploys the Django API to an existing Railway staging service and the React frontend as a Vercel preview deployment.

GitHub Actions is the build/deployment runner; it is not a persistent application host. The API, database and Redis must run in the hosting project.

## One-time provider setup

### Railway

1. Create a Railway project and an environment named `staging`.
2. Add a MySQL service and a Redis service.
3. Add a service named exactly `shopconnect-api`; configure its source/root directory as the repository's `backend` directory.
4. Generate a public HTTPS domain for `shopconnect-api`.
5. Set these variables on `shopconnect-api` (use Railway's reference-variable picker for the MySQL and Redis service values):

| Variable | Value |
|---|---|
| `DJANGO_SECRET_KEY` | A unique long random secret |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | The Railway API hostname, without scheme |
| `DJANGO_CORS_ALLOWED_ORIGINS` | The exact Vercel staging origin, including `https://` |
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

Do not use the local console email backend for a browser-based OTP test. Without SMTP, the API may accept the request but the user will not receive an email.

The Railway service uses `backend/railway.json`: it builds from `backend/Dockerfile`, runs migrations on startup and exposes the health endpoint.

### Vercel

1. Import this GitHub repository into Vercel.
2. Set the Vercel project's Root Directory to `frontend`.
3. Ensure its project is connected to the same repository.
4. Use a stable staging domain/origin so the Railway CORS allowlist can match it.

### GitHub repository secrets

Add these under **Settings → Secrets and variables → Actions → Secrets**:

- `RAILWAY_TOKEN`: project token for the Railway staging project.
- `VERCEL_TOKEN`: Vercel access token.
- `VERCEL_ORG_ID`: Vercel team/user scope ID.
- `VERCEL_PROJECT_ID`: Vercel project ID.

Add this under **Settings → Secrets and variables → Actions → Variables**:

- `VITE_API_BASE_URL`: full API base URL, for example `https://your-api-host.example/api/v1`.
- `VERCEL_STAGING_DOMAIN`: stable staging hostname assigned to the Vercel project, without `https://`, for example `shopconnect-staging.example.com`.

Keep credentials in GitHub Secrets or the hosting provider's secret manager. Never commit them to this repository.

## Run the deployment

1. Open the repository's **Actions** tab.
2. Select **ShopConnect Staging Deployment**.
3. Select **Run workflow** on `feature/stage-1-auth-onboarding`.
4. Set `deploy_staging` to true.
5. Inspect the Railway and Vercel deployment steps and open the Vercel preview URL from the workflow log.

The API CORS origin must match the deployed frontend origin exactly. If Vercel produces a new preview hostname on each run, configure a stable staging domain for the Vercel project and use that same origin in `DJANGO_CORS_ALLOWED_ORIGINS`.

## First browser smoke test

1. Confirm `/api/v1/health/` returns JSON with `status: ok`.
2. Register a shopkeeper using an email address you control.
3. Confirm the OTP arrives by email and verify it.
4. Submit the shop details and confirm the shop is pending.
5. Create the first platform admin once: open the `shopconnect-api` service's Railway deployment shell/console and run `python manage.py createsuperuser`. Use a strong unique password. The account then signs in to the ShopConnect UI through the email OTP flow; do not expose an unauthenticated admin-creation endpoint.
6. Approve the shop as admin.
7. Sign in as the shopkeeper and invite a customer.
8. Sign in as the invited customer.

## Important Stage 1 limitations

- The current UI implements authentication, shop registration, admin review and invitations. Catalogue and order screens are later stages, not part of this deployment.
- The frontend keeps the access token in memory; a browser refresh signs the user out.
- Run the MySQL/Redis CI checks before deploying. CI does not prove that a third-party SMTP account or the provider's runtime environment is configured correctly.
- Do not expose Django admin or create a public test admin account with a weak password.
- Use test-only email addresses and synthetic shop/customer information.
