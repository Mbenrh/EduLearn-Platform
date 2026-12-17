# Environment Configuration

## Frontend

The root `.env.example` documents:

| Variable | Purpose | Default |
|---|---|---|
| `VITE_API_URL` | Django API base URL | `http://localhost:8000/api` |

Do not place secrets in `VITE_*` variables.

## Backend

The backend example is `backend/.env.example`.

| Variable | Purpose | Required |
|---|---|---|
| `DEBUG` | Django debug mode | Optional; development only |
| `SECRET_KEY` | Django cryptographic key | Required outside local development |
| `ALLOWED_HOSTS` | Django allowed hosts | Required outside local development |
| `CORS_ALLOWED_ORIGINS` | Browser origins | Required outside local development |
| `DATABASE_ENGINE` | Optional SQL Server switch | Optional |
| `DATABASE_URL` | SQLite/PostgreSQL-compatible database URL | Optional |
| `DATABASE_NAME` | SQL Server database name | SQL Server only |
| `DATABASE_HOST` | SQL Server host | SQL Server only |
| `ODBC_DRIVER` | SQL Server driver | SQL Server only |
| `GROQ_API_KEY` | Groq integration | Optional |
| `GROQ_MODEL` | Groq model | Optional |
| `GROQ_TIMEOUT` | Groq timeout | Optional |
| `RAG_EMBEDDING_MODEL` | Local embedding model | Optional |
| `RAG_VECTORSTORE_PATH` | ChromaDB storage path | Optional |
| `EMAIL_HOST` | SMTP host | Optional |
| `EMAIL_HOST_USER` | SMTP account | Optional |
| `EMAIL_HOST_PASSWORD` | SMTP secret | Optional |
| `ADMIN_NOTIFICATION_EMAIL` | Administrator notification address | Optional |
| `PROCTORING_API_URL` | Server-only FastAPI URL | Optional |
| `PROCTORING_API_KEY` | Server-only FastAPI key | Required if integration is used |
| `PROCTORING_TIMEOUT_SECONDS` | FastAPI timeout | Optional |
| `PROCTORING_RETENTION_DAYS` | Institutional retention setting | Optional |
| `SECURE_SSL_REDIRECT` | Redirect HTTP to HTTPS | Production setting |
| `SESSION_COOKIE_SECURE` | HTTPS-only session cookie | Production setting |
| `CSRF_COOKIE_SECURE` | HTTPS-only CSRF cookie | Production setting |
| `SECURE_HSTS_SECONDS` | HSTS duration | Production setting |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | HSTS subdomain policy | Production setting |
| `SECURE_HSTS_PRELOAD` | HSTS preload policy | Production setting |

## Local development

```text
DEBUG=True
SECRET_KEY=<private long local value>
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:8443
SECURE_SSL_REDIRECT=False
SESSION_COOKIE_SECURE=False
CSRF_COOKIE_SECURE=False
SECURE_HSTS_SECONDS=0
```

## Production

- set `DEBUG=False`
- set a strong private `SECRET_KEY`
- set explicit allowed hosts
- set explicit CORS origins
- enable HTTPS and cookie protection
- configure HSTS only after confirming HTTPS coverage
- keep third-party API keys and database credentials server-side
