# Architecture

## Overview

EduLearn is a Django REST backend with a React single-page frontend.

```text
Browser / React SPA
        |
        | JWT HTTP requests
        v
Django REST API
        |
        +-- ORM --> SQLite / SQL Server / configured database
        +-- Groq and RAG services
        +-- optional FastAPI proctoring service
```

## Backend

Django applications are separated by domain:

- `accounts`
- `courses`
- `quizzes`
- `progress`
- `complaints`
- `chatbot`
- `rag`
- `dashboard`
- `core`

The backend owns users, roles, courses, enrollments, lessons, quizzes, attempts, grading, progress, notifications, documents, and report state.

## Frontend

The React frontend owns navigation and presentation only. It uses the existing Django API and JWT flow and includes role-specific dashboards for administrators, teachers, and students.

Frontend routes are grouped by role and protected in `src/routes/index.tsx`.

## Authentication

SimpleJWT issues access and refresh tokens. The frontend stores the token state in browser `localStorage` and attaches access tokens to Axios requests.

Refresh-token rotation and blacklist behavior are configured in Django settings.

## API communication

The frontend uses `/api` route groups through a shared Axios client:

- `/api/auth/`
- `/api/users/`
- `/api/courses/`
- `/api/quizzes/`
- `/api/progress/`
- `/api/dashboard/`
- `/api/complaints/`
- `/api/chat/`
- `/api/chatbot/`
- `/api/rag` and `/api/documents`

## Database

SQLite is the default local database. SQL Server is supported through `DATABASE_ENGINE=sqlserver`. Django ORM migrations are application-owned.

Uploaded files use Django `MEDIA_ROOT`.

## Main workflows

- Registration/login/profile
- Admin user management
- Teacher course and quiz management
- Student enrollment and lesson completion
- Quiz attempts and submission grading
- Role dashboards and progress
- Complaints and notifications
- Chatbot and RAG course assistance
- Optional per-quiz proctoring configuration

## Proctoring boundary

AI proctoring is optional. Django creates and closes proctoring sessions through a server-side service client. FastAPI owns vision session and event records. Django owns quiz attempts and human-review outcomes.

This repository does not contain the FastAPI or computer-vision implementation.
