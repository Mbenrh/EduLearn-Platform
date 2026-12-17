# Installation Guide

## Prerequisites

- Python 3.10 or newer
- Node.js 22 (declared in `.mise.toml`)
- pnpm 10 or npm
- SQLite for local development
- Optional SQL Server and Microsoft ODBC Driver 18

## Backend setup

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```

Linux/macOS:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```

## Frontend setup

From the project root:

```powershell
npm install
npm run dev
```

Or, if pnpm is the approved package manager:

```powershell
pnpm install
pnpm dev
```

The Vite server uses port `8443` in the existing configuration.

## Environment

Copy `.env.example` at the project root for the frontend. Copy `backend/.env.example` for Django.

Set private values in server environment variables or `backend/.env`; never commit real credentials.

## Database

SQLite is the default.

For SQL Server:

1. Create an empty database.
2. Set `DATABASE_ENGINE=sqlserver`.
3. Set `DATABASE_NAME`, `DATABASE_HOST`, and `ODBC_DRIVER`.
4. Run migrations.

Do not copy or delete an existing SQLite database automatically.

## Tests

```powershell
cd backend
python -m pytest
python manage.py check
python manage.py spectacular --validate --fail-on-warn --file NUL
```

Frontend build:

```powershell
npm run build
```

## Troubleshooting

- Missing migrations: run `python manage.py migrate`.
- Missing Groq key: the application can use configured mock behavior for local AI features.
- RAG model download: first use may download the configured sentence-transformer model.
- CORS errors: verify `CORS_ALLOWED_ORIGINS`.
- JWT 401 errors: verify access/refresh token state and backend URL.
- SQL Server migration errors: use the existing backend README workaround only after reviewing the migration state.
