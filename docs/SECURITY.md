# Security

## Reporting vulnerabilities

Do not publish a suspected vulnerability in a public issue before it is addressed.

Create a private maintainer communication channel or use the repository's future security policy when a private reporting mechanism is available.

Include:

- affected component
- reproduction steps
- impact
- proposed mitigation

## Environment and secrets

- Store Django secrets and API keys in environment variables.
- Never commit `.env` files or real credentials.
- Use private, strong values in production.
- Never expose FastAPI API keys through `VITE_*` variables or frontend source.
- Rotate secrets if they have been committed or shared.

## Django

Verified settings include:

- Django REST Framework JWT authentication
- role-based DRF permissions
- `ALLOWED_HOSTS`
- CORS origin allowlisting
- CSRF middleware
- content-type nosniff protection
- configurable HTTPS redirect and secure cookies
- configurable HSTS

Production deployments must set `DEBUG=False`, an explicit secret, explicit allowed hosts, explicit CORS origins, and HTTPS.

## Frontend tokens

The current frontend stores JWT state in `localStorage`. This is exposed to browser JavaScript and should be reviewed against the application's XSS threat model before public deployment.

No frontend change was made as part of this low-risk documentation/configuration pass.

## Uploaded data

The application accepts profile, complaint, course document, and media uploads. Upload directories and local SQLite databases are excluded from source publication but must be secured on servers.

Do not commit:

- student records
- avatar or complaint evidence files
- course documents
- local databases
- JWT or API secrets
- logs or cache exports

## AI limitations

AI and vision indicators are probabilistic decision support, not proof of misconduct. Human review is required for consequential academic decisions.
