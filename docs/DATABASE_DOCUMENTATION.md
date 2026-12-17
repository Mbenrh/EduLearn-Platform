# Database Documentation

## Database systems

- SQLite: default local database
- SQL Server: optional Windows Authentication configuration
- any django-environ-compatible database URL: fallback database configuration

The configured database does not include the separate AI proctoring database.

## Principal models

### Accounts

- `User`
- `PremiumAIUsage`
- role-filtered proxies for admin, teacher, and student

### Courses

- `Course`
- `Lesson`
- `Enrollment`

### Quizzes

- `Quiz`
- `Question`
- `Choice`
- `QuizAttempt`
- `AttemptAnswer`

### Progress

- `LessonProgress`
- `Progression`

### Supporting applications

- `Complaint`
- `ChatSession`
- `ChatMessage`
- `Notification`
- `CourseDocument`
- `DocumentChunk`

## Migration strategy

Use Django migrations:

```powershell
python manage.py makemigrations --check --dry-run
python manage.py migrate
```

Do not reset, truncate, or delete migrations/data without approval.

## Seed data

`python manage.py seed_demo` creates repeatable demonstration data. Demo credentials are documented separately in `backend/README.md` and should not be used in production.

## Relationships

- A course belongs to a teacher and has lessons.
- A student enrollment links a student to a course.
- A quiz belongs to a course and teacher.
- A quiz attempt belongs to a student and quiz.
- Attempt answers belong to an attempt and question.
- RAG document chunks belong to course documents.

## Media

Uploaded complaint evidence, avatars, and course documents use Django `MEDIA_ROOT`. These files are private application data and must not be committed.
