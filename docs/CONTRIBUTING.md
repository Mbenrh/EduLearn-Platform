# Contributing

## Development setup

1. Fork or clone the repository.
2. Create a Python virtual environment.
3. Install `backend/requirements.txt`.
4. Copy `backend/.env.example` to `backend/.env`.
5. Run migrations and seed demo data.
6. Install frontend dependencies with the approved package manager.
7. Run backend and frontend development servers.

## Coding conventions

- Preserve existing Django app boundaries.
- Preserve existing API field names and response formats.
- Use existing Django permissions and ownership checks.
- Keep migrations compatible and non-destructive.
- Add focused tests for behavior changes.
- Do not alter frontend appearance or user workflows unless a change is explicitly approved.
- Do not commit secrets or local data.

## Testing

Run:

```powershell
cd backend
python -m pytest
python manage.py check
python manage.py spectacular --validate --fail-on-warn --file NUL
npm run build
```

## Pull requests

Include:

- purpose of the change
- files and modules affected
- test commands and results
- migrations
- security or privacy impact
- screenshots only for explicitly approved UI changes

Do not include generated dependencies, databases, media uploads, credentials, or private student data.
