# API Documentation

## Base URL

The frontend default is `http://localhost:8000/api`.

## Authentication

Most endpoints require a JWT bearer access token:

```http
Authorization: Bearer <access-token>
```

Public auth endpoints include registration and login. Refresh requires a valid refresh token.

## Route groups

| Area | Prefix |
|---|---|
| Authentication | `/api/auth/` |
| Users | `/api/users/` |
| Courses | `/api/courses/` |
| Quizzes | `/api/quizzes/` |
| Quiz attempt submissions | `/api/attempts/` |
| Progress | `/api/progress/` |
| Dashboards | `/api/dashboard/` |
| Complaints | `/api/complaints/` |
| Chatbot | `/api/chat/` and `/api/chatbot/` |
| Notifications | `/api/notifications/` |
| RAG | `/api/documents/` and `/api/` |

## Authentication

- `POST /api/auth/register/`
- `POST /api/auth/login/`
- `POST /api/auth/token/refresh/`
- `POST /api/auth/logout/`
- `GET/PATCH /api/auth/me/`
- `POST /api/auth/change-password/`

## Courses and progress

- `GET/POST /api/courses/`
- `GET/PATCH/DELETE /api/courses/{id}/`
- `POST /api/courses/{id}/enroll/`
- `GET /api/courses/enrollments/mine/`
- `POST /api/courses/{course_id}/lessons/{lesson_id}/complete/`
- `GET /api/progress/mine/`

Course and lesson operations preserve the existing ownership and enrollment permissions.

## Quizzes

- `GET/POST /api/quizzes/`
- `GET/PATCH/DELETE /api/quizzes/{id}/`
- `POST /api/quizzes/{id}/attempts/`
- `POST /api/attempts/{attempt_id}/submit/`
- `GET /api/quizzes/{id}/attempts/`
- `GET /api/quizzes/{id}/results/`
- `GET /api/quizzes/{id}/results-csv/`
- `GET /api/quizzes/{id}/attempts/pending/`
- `PATCH /api/attempts/{attempt_id}/answers/{answer_id}/override/`
- `POST /api/quizzes/{quiz_id}/report-fraud/`

## Proctoring extension

The Django backend exposes authenticated attempt-specific proxy endpoints:

- `POST /api/quizzes/attempts/{attempt_id}/proctoring/frame/`
- `POST /api/quizzes/attempts/{attempt_id}/proctoring/source-status/`
- `GET /api/quizzes/attempts/{attempt_id}/proctoring/report/`
- `PATCH /api/quizzes/attempts/{attempt_id}/proctoring/report/`

These endpoints require server-side proctoring configuration and ownership/role checks. Permanent FastAPI credentials remain server-side.

## Pagination

List endpoints use Django REST Framework pagination:

```json
{
  "count": 0,
  "next": null,
  "previous": null,
  "results": []
}
```

## Error responses

The application uses DRF error responses or the project custom exception envelope:

```json
{
  "detail": "Human-readable error",
  "errors": {}
}
```

## OpenAPI

The live schema and interactive Swagger UI are available at:

- `/api/schema/`
- `/api/docs/`
