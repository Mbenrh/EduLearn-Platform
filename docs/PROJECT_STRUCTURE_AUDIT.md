# Project Structure Audit

## Audit scope

This audit covers the E-Learning project directory:

`C:\Users\mariembenrh\E-Learning-Platform`

It does not include the parent AI Proctoring application or other E-Learning copies.

## Technology stack

- Backend: Python, Django 5.2, Django REST Framework 3.16
- Authentication: SimpleJWT with refresh-token rotation and blacklist
- Database: SQLite fallback, optional SQL Server branch, django-environ database URLs
- API schema: drf-spectacular
- Frontend: React 19, TypeScript, Vite 8, Tailwind CSS 4
- Frontend state: TanStack Query
- HTTP: Axios
- UI support: React Hook Form, Zod, Recharts, Lucide React
- Testing: pytest-django
- External AI features: Groq, ChromaDB, sentence-transformers, pypdf, gTTS

## Repository state

The target directory is not a standalone Git repository. It is located inside the parent repository:

`C:\Users\mariembenrh\ai-proctoring-system`

The parent currently has:

- branch `master`
- no commits
- no configured remote
- no tracked files inside the target at audit time
- 226 untracked files inside the target

This state requires explicit repository initialization and publication planning. No commit, remote, branch, or history change was made during the audit.

## Project directory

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
.figma/
docs/
.env.example
package.json
package-lock.json
pnpm-lock.yaml
vite.config.ts
```

## Backend modules

- `accounts`: custom email user, roles, JWT login, profile, password, premium usage, and admin user management
- `courses`: courses, lessons, enrollment, publishing, documents, podcast/flashcard/translation features
- `quizzes`: quiz authoring, questions, choices, attempts, answers, grading, strict mode, optional proctoring, reports
- `progress`: lesson and course progress
- `complaints`: complaint records and administrator handling
- `chatbot`: chat sessions and messages
- `rag`: course-document indexing and retrieval
- `dashboard`: role-specific aggregation views
- `core`: notifications and shared services

## Database architecture

The backend uses Django ORM models with migrations in each application.

Principal relationships:

- `Course` belongs to a teacher and contains lessons
- `Enrollment` connects a student to a course
- `Quiz` belongs to a course and teacher
- `Question` belongs to a quiz and contains choices
- `QuizAttempt` connects a student to a quiz
- `AttemptAnswer` connects an attempt to a question and optional selected choice
- `LessonProgress` records lesson/course progress
- `ChatSession` owns chat messages
- `CourseDocument` owns RAG chunks

Migration and constraint changes already present in the project must be reviewed as ordinary Django migrations, without deleting or resetting existing data.

## Authentication and permissions

- Custom `User.USERNAME_FIELD = email`
- JWT access and refresh tokens
- refresh rotation and refresh blacklist
- role enum: `ADMIN`, `ENSEIGNANT`, `ETUDIANT`
- custom permissions for teacher, student, and admin operations
- ownership checks for teacher resources and attempt reports

The frontend stores JWT state in `localStorage`. This is a verified XSS exposure consideration for open-source deployment hardening.

## Frontend architecture

- React Router role-protected routes
- shared application layout
- TanStack Query API data hooks
- Axios shared client
- role-specific dashboard, course, quiz, chatbot, complaint, and profile pages
- quiz player for ordinary and optional/mandatory proctoring workflows
- existing Vite build configuration and Figma Make-specific configuration

Frontend visual and behavioral files were inspected only. No frontend redesign or behavior change was made during audit.

## External integrations

- Groq for AI generation and revision features
- ChromaDB and sentence-transformers for RAG
- gTTS for audio/course features
- optional Django-to-FastAPI proctoring integration
- optional SQL Server

## Tests

The backend contains test modules for authentication, courses, quizzes, progress, complaints, chatbot, RAG, notifications, LLM behavior, and class-diagram compatibility.

The repository has 23 migration files and 123 test functions counted by source inspection. Earlier validation in this session recorded 126 passing Django tests for the full LMS suite.

## Technical debt identified

- No standalone Git repository or remote
- No root README
- Backend README is the only substantial project documentation
- No Docker/compose files in this project directory
- Duplicate package-lock and pnpm-lock files
- Figma Make-specific configuration remains in the open-source build config
- `courses/views.py`, `chatbot/views.py`, `quizzes/views.py`, and `quizzes/serializers.py` are large maintenance hotspots
- Django views contain repeated business logic and mixed response/notification behavior
- frontend JWT state in `localStorage`
- weak local Django secret fallback
- explicit production HTTPS/HSTS settings were missing before this Phase 8 low-risk update
- no GitHub issue, pull request, security, or release templates
- no license file or license decision

## Safe cleanup candidates, requiring approval

- Remove or ignore Figma Make platform-only cache scripts if they are not required
- Choose one canonical frontend package manager
- Add a professional root README
- Consolidate or archive development-only planning documents
- Remove generated build/dependency artifacts only through Git-safe cleanup
- Remove private media/database artifacts only after user data review

No deletion or relocation was performed during Stage A.
