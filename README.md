# EduLearn E-Learning Platform

EduLearn is a Django and React learning management system for courses, lessons, learning materials, progress, quizzes, role dashboards, complaints, notifications, chatbot assistance, and RAG-based course support.

AI proctoring integration is optional and belongs to a separate connected service. It does not replace or globally enable LMS functionality.

## Main features

- Student, teacher, and administrator accounts
- JWT authentication and role-based authorization
- Published course catalog and course enrollment
- Ordered lessons and learning materials
- Student progress and learning dashboards
- Quiz creation, attempts, grading, results, and CSV export
- Optional teacher-configured AI proctoring
- Teacher and administrator reporting workflows
- Course documents and RAG-assisted chatbot features
- Complaints and notifications

## Technology

### Backend

- Python
- Django 5.2
- Django REST Framework
- SimpleJWT
- django-environ
- SQLite, SQL Server, or another django-environ-compatible database
- pytest-django

### Frontend

- React 19
- TypeScript
- Vite
- Tailwind CSS
- TanStack Query
- Axios

## Roles

- `ADMIN`: platform administration and authorized reporting
- `ENSEIGNANT`: course, quiz, lesson, and attempt management
- `ETUDIANT`: enrollment, learning, attempts, progress, and profile

## Project structure

```text
backend/
  accounts/
  chatbot/
  complaints/
  core/
  courses/
  dashboard/
  progress/
  quizzes/
  rag/
  config/
src/
  api/
  components/
  context/
  pages/
  routes/
docs/
.env.example
package.json
backend/requirements.txt
```

## Prerequisites

- Python 3.10 or newer
- Node.js 22 and pnpm 10 are declared in `.mise.toml`
- npm remains usable through `package-lock.json`
- SQLite for the simplest local setup

## Local setup

### One-command setup

```powershell
.\setup.ps1
.\start.ps1
```

The setup script creates a local virtual environment and `.env` only when those
paths do not exist. It does not overwrite an existing environment file or
database.

### Backend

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

See [docs/INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md) for Linux and troubleshooting notes.

### Frontend

```powershell
npm install
npm run dev
```

The frontend is configured for `http://localhost:8443` in the Vite server configuration. It uses `VITE_API_URL`, defaulting to `http://localhost:8000/api`.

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

## API documentation

- Swagger UI: `http://127.0.0.1:8000/api/docs/`
- OpenAPI JSON: `http://127.0.0.1:8000/api/schema/`
- Detailed LMS API notes: [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md)

## Configuration

Copy the environment examples and replace placeholders:

- Frontend: `.env.example`
- Backend: `backend/.env.example`

Never commit real secrets or `.env` files. See [docs/ENVIRONMENT_CONFIGURATION.md](docs/ENVIRONMENT_CONFIGURATION.md).

## Screenshots

Screenshots should be added only from the existing application after final visual review.

## Security

See [docs/SECURITY.md](docs/SECURITY.md). Report vulnerabilities privately instead of publishing sensitive details in public issues.

## Contributing

See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md).

## License

This repository uses the MIT License. Third-party dependencies retain their own
licenses and attribution requirements; see [THIRD_PARTY.md](THIRD_PARTY.md).
