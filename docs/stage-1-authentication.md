# Stage 1 — Authentication and shop onboarding

## Account roles

- CUSTOMER: can sign in only after an approved shop has invited their email; a customer has one shop membership.
- SHOPKEEPER: created through the verified shop registration flow; owns one shop.
- ADMIN: platform staff account created operationally with Django `createsuperuser` or assigned by a trusted administrator. A client request can never choose or self-assign this role.

The API checks role and shop ownership on every protected operation. Hiding a button in React is not authorization.

## Authentication flow

### Customer or existing account

1. Shopkeeper invites the customer's email from an approved shop.
2. Customer requests an OTP using `POST /api/v1/otp/request/` with purpose `LOGIN`.
3. The OTP is emailed and is valid for five minutes.
4. Customer submits challenge ID and six-digit code to `POST /api/v1/otp/verify/`.
5. The backend verifies the hashed OTP, creates the customer account/membership if needed, and returns JWT access/refresh tokens.

Unknown email addresses receive a generic request response and a non-existent opaque challenge ID; no OTP is sent. A customer already linked to another shop cannot accept a second shop invitation.

### Shopkeeper registration

1. Request OTP with purpose `SHOPKEEPER_SIGNUP`.
2. Verify the OTP. The API returns a short-lived, one-time signup token.
3. Submit the token and shop details to `POST /api/v1/shops/register/`.
4. The API creates a SHOPKEEPER account and a PENDING shop.
5. The shopkeeper signs in using the normal LOGIN purpose after registration. Pending shopkeepers can see their review status, but cannot invite customers or use shop operations.

### Admin approval

1. Create the first platform admin operationally with `python manage.py createsuperuser`.
2. Admin signs in with the normal LOGIN OTP flow.
3. Admin loads `GET /api/v1/admin/shops/pending/`.
4. Admin approves or rejects with `POST /api/v1/admin/shops/{id}/review/`.
5. Rejection requires a reason. The API records reviewer and review timestamp and notifies the shop owner.

## API endpoints

| Method | Endpoint | Access |
|---|---|---|
| POST | `/api/v1/otp/request/` | Public, rate limited |
| POST | `/api/v1/otp/verify/` | Public, OTP challenge |
| POST | `/api/v1/shops/register/` | Public, one-time signup grant |
| POST | `/api/v1/auth/token/refresh/` | Refresh token |
| GET | `/api/v1/auth/me/` | Authenticated |
| GET | `/api/v1/shops/me/` | Shopkeeper |
| GET/POST | `/api/v1/shops/me/invitations/` | Approved shopkeeper |
| GET | `/api/v1/admin/shops/pending/` | Platform admin |
| POST | `/api/v1/admin/shops/{id}/review/` | Platform admin |

## OTP safeguards

- Six-digit cryptographically random code.
- Only a password hash of the OTP is stored.
- Five-minute expiry and one-time consumption.
- Five failed attempts maximum.
- 60-second resend cooldown.
- Five requests per email and IP per 15-minute window.
- Generic request response to reduce account enumeration.
- OTP values must never be logged in production.
- Redis is configured as the shared cache for request throttling.

## Local email

The example environment uses Django's console email backend. OTP messages appear in the backend container output for local development. Configure SMTP credentials in `backend/.env` for real email delivery. Never commit SMTP passwords or production secrets.

## Admin bootstrap

Run inside the backend container:

```bash
docker compose exec backend python manage.py createsuperuser
```

The admin account is a Django staff/superuser. It can use the OTP LOGIN purpose; the API assigns ADMIN only from the trusted staff flag or existing role record.

## Security note

The React client currently keeps the access token in memory only; refreshing the browser signs the user out. This avoids persisting bearer tokens in localStorage during the first implementation. A production session strategy (preferably secure HttpOnly cookies with CSRF protection, or a carefully designed refresh-token flow) must be completed before public launch.
