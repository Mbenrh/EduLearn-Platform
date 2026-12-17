import csv
import logging
from statistics import mean

from django.conf import settings
from django.core.mail import send_mail
from django.db import models, transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import ScopedRateThrottle
from drf_spectacular.utils import extend_schema

from accounts.models import User
from accounts.permissions import (
    IsOwnerOrAdmin,
    IsPremiumUser,
    IsStudent,
    IsTeacher,
)
from courses.models import Enrollment
from core.models import Notification
from quizzes.models import Quiz, QuizAttempt
from quizzes.serializers import (
    AttemptListSerializer,
    AttemptResultsSerializer,
    AttemptReviewSerializer,
    AttemptStartSerializer,
    AttemptSubmitSerializer,
    TeacherAnswerOverrideSerializer,
    QuizReadSerializer,
    QuizWriteSerializer,
)
from quizzes.generation import (
    QuizGenerationRequestSerializer,
    generate_quiz_draft,
)
from quizzes.models import AttemptAnswer
from quizzes.serializers import AttemptReviewAnswerSerializer
from quizzes.grading import recalculate_attempt
from quizzes.revision import (
    RevisionPlanSerializer,
    generate_revision_plan,
)
from quizzes.proctoring_service import (
    ProctoringService,
    ProctoringServiceError,
)

logger = logging.getLogger(__name__)


class ProctoringUnavailable(APIException):
    status_code = 503
    default_detail = "Mandatory AI proctoring is unavailable."
    default_code = "proctoring_unavailable"



def ensure_attempt_proctoring(attempt):
    if not attempt.quiz.proctoring_enabled:
        if attempt.proctoring_status != "disabled":
            attempt.proctoring_status = "disabled"
            attempt.save(update_fields=("proctoring_status",))
        return

    service = ProctoringService()

    # Check whether an existing session is still valid.
    if attempt.proctoring_session_id:
        try:
            existing_session = service.get_session(
                attempt.proctoring_session_id
            )

            if not existing_session.get("closed", False):
                return

            logger.info(
                "Proctoring session %s is closed for attempt %s. "
                "Creating a replacement.",
                attempt.proctoring_session_id,
                attempt.id,
            )

        except ProctoringServiceError as exc:
            if "HTTP 404" not in str(exc):
                logger.warning(
                    "Could not verify proctoring session for "
                    "attempt %s: %s",
                    attempt.id,
                    exc,
                )
                attempt.proctoring_status = "unavailable"
                attempt.save(update_fields=("proctoring_status",))

                if attempt.quiz.proctoring_required:
                    raise ProctoringUnavailable()
                return

            logger.info(
                "Stale proctoring session %s for attempt %s. "
                "Creating a replacement.",
                attempt.proctoring_session_id,
                attempt.id,
            )

        # Clear the stale or closed session reference.
        attempt.proctoring_session_id = ""
        attempt.proctoring_status = ""
        attempt.save(
            update_fields=(
                "proctoring_session_id",
                "proctoring_status",
            )
        )

    # Create a new session.
    try:
        result = service.create_session(attempt)

    except ProctoringServiceError as exc:
        logger.warning(
            "Could not create proctoring session for attempt %s: %s",
            attempt.id,
            exc,
        )
        attempt.proctoring_status = "unavailable"
        attempt.save(update_fields=("proctoring_status",))

        if attempt.quiz.proctoring_required:
            raise ProctoringUnavailable()
        return

    attempt.proctoring_session_id = result["session_id"]
    attempt.proctoring_status = "active"
    attempt.proctoring_started_at = timezone.now()
    attempt.proctoring_closed_at = None

    attempt.save(
        update_fields=(
            "proctoring_session_id",
            "proctoring_status",
            "proctoring_started_at",
            "proctoring_closed_at",
        )
    )

class IsQuizOwnerOrAdmin(IsOwnerOrAdmin):
    owner_field = "teacher"


def optimized_quizzes():
    return (
        Quiz.objects.select_related("course", "teacher")
        .prefetch_related("questions__choices")
        .annotate(attemptCount=models.Count("attempts", distinct=True))
    )


def optimized_attempts():
    return (
        QuizAttempt.objects.select_related("quiz", "student")
        .prefetch_related(
            "quiz__questions__choices",
            "attempt_answers__question__choices",
        )
    )


class QuizViewSet(viewsets.ModelViewSet):
    queryset = Quiz.objects.none()
    permission_classes = [IsAuthenticated]
    search_fields = ["title", "course__title"]
    filterset_fields = ["course"]
    ordering_fields = ["created_at", "title"]
    ordering = ["-created_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset
        user = self.request.user
        queryset = optimized_quizzes()
        if user.role == User.Role.ADMIN:
            return queryset
        if user.role == User.Role.TEACHER:
            return queryset.filter(teacher=user)
        return queryset.filter(
            course__is_published=True,
            course__enrollments__student=user,
        ).distinct()

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), IsTeacher()]
        if self.action == "attempts" and self.request.method == "POST":
            permissions = [IsAuthenticated(), IsStudent()]
            if not self.request.user.is_authenticated:
                return permissions
            quiz_id = self.kwargs.get("pk")
            is_final = Quiz.objects.filter(pk=quiz_id, is_final=True).exists()
            if is_final:
                permissions.append(IsPremiumUser())
            return permissions
        if self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsQuizOwnerOrAdmin()]
        if self.action in ("results", "attempts", "results_csv"):
            return [IsAuthenticated()]
        if self.action == "start":
            return [IsAuthenticated(), IsStudent()]
        return super().get_permissions()

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return QuizWriteSerializer
        return QuizReadSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["student_safe"] = self.request.user.role == User.Role.STUDENT
        return context

    @action(detail=True, methods=["get", "post"], url_path="attempts")
    @transaction.atomic
    def attempts(self, request, pk=None):
        quiz = self.get_object()
        if request.method == "POST":
            quiz = get_object_or_404(Quiz.objects.select_for_update(), pk=quiz.pk)
            if request.user.role != User.Role.STUDENT:
                raise PermissionDenied("Only students can start quiz attempts.")
            if not Enrollment.objects.filter(
                student=request.user,
                course=quiz.course,
            ).exists():
                raise PermissionDenied("Enroll in the course before starting its quiz.")
            active_attempt = QuizAttempt.objects.filter(
                quiz=quiz,
                student=request.user,
                completed_at__isnull=True,
            ).first()
            if active_attempt is not None:
                ensure_attempt_proctoring(active_attempt)
                return Response(
                    AttemptStartSerializer(
                        active_attempt,
                        context={"student_safe": True},
                    ).data,
                    status=status.HTTP_200_OK,
                )
            if not quiz.allow_multiple_attempts and QuizAttempt.objects.filter(
                quiz=quiz,
                student=request.user,
                completed_at__isnull=False,
            ).exists():
                raise PermissionDenied(
                    "This quiz allows only one submitted attempt."
                )
            attempt = QuizAttempt.objects.create(quiz=quiz, student=request.user)
            ensure_attempt_proctoring(attempt)
            return Response(
                AttemptStartSerializer(
                    attempt,
                    context={"student_safe": True},
                ).data,
                status=status.HTTP_201_CREATED,
            )
        if request.user.role not in (User.Role.TEACHER, User.Role.ADMIN):
            raise PermissionDenied("Only the quiz teacher or an admin can view results.")
        attempts = optimized_attempts().filter(quiz=quiz, completed_at__isnull=False)
        page = self.paginate_queryset(attempts)
        serializer = AttemptListSerializer(
            page if page is not None else attempts,
            many=True,
            context=self.get_serializer_context(),
        )
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="results")
    def results(self, request, pk=None):
        quiz = self.get_object()
        if request.user.role not in (User.Role.TEACHER, User.Role.ADMIN):
            raise PermissionDenied("Only the quiz teacher or an admin can view results.")
        attempts = list(
            optimized_attempts().filter(quiz=quiz, completed_at__isnull=False)
        )
        score_values = [attempt.score for attempt in attempts]
        total = len(attempts)
        distribution = [
            {
                "range": label,
                "count": sum(low <= score <= high for score in score_values),
            }
            for label, low, high in (
                ("0–20%", 0, 20),
                ("21–40%", 21, 40),
                ("41–60%", 41, 60),
                ("61–80%", 61, 80),
                ("81–100%", 81, 100),
            )
        ]
        data = {
            "attemptCount": total,
            "averageScore": round(mean(score_values)) if score_values else 0,
            "passRate": (
                round(sum(attempt.passed for attempt in attempts) * 100 / total)
                if total
                else 0
            ),
            "distribution": distribution,
            "attempts": AttemptListSerializer(
                attempts,
                many=True,
                context=self.get_serializer_context(),
            ).data,
        }
        return Response(data)

    @action(detail=True, methods=["get"], url_path="proctoring-summary")
    def proctoring_summary(self, request, pk=None):
        quiz = self.get_object()
        if request.user.role not in (User.Role.TEACHER, User.Role.ADMIN):
            raise PermissionDenied(
                "Only the quiz instructor or an administrator can view proctoring summaries."
            )
        if (
            request.user.role == User.Role.TEACHER
            and quiz.teacher_id != request.user.id
        ):
            raise PermissionDenied(
                "Only the quiz instructor or an administrator can view proctoring summaries."
            )

        attempts = optimized_attempts().filter(
            quiz=quiz,
            completed_at__isnull=False,
        )
        service = ProctoringService()
        rows = []

        for attempt in attempts:
            event_counts = {}
            direction_counts = {}
            max_duration = 0.0
            frame_count = 0
            service_available = bool(attempt.proctoring_session_id)

            if attempt.proctoring_session_id:
                try:
                    history = service.get_history(
                        attempt.proctoring_session_id,
                        limit=1000,
                        offset=0,
                    )
                    frame_count = len(history.get("history", []))

                    events = service.get_events(
                        attempt.proctoring_session_id,
                        limit=1000,
                        offset=0,
                    ).get("events", [])

                    for event in events:
                        event_type = str(
                            event.get("event_type") or "UNKNOWN"
                        )
                        event_counts[event_type] = (
                            event_counts.get(event_type, 0) + 1
                        )

                        data = event.get("data")
                        if not isinstance(data, dict):
                            continue

                        direction = data.get("direction")
                        if direction:
                            direction = str(direction).upper()
                            direction_counts[direction] = (
                                direction_counts.get(direction, 0) + 1
                            )

                        duration = data.get("duration_seconds")
                        if isinstance(duration, (int, float)):
                            max_duration = max(
                                max_duration,
                                float(duration),
                            )
                except ProctoringServiceError:
                    service_available = False

            total_events = sum(event_counts.values())
            face_absence_count = event_counts.get("FACE_NOT_FOUND", 0)
            multiple_faces_count = event_counts.get("MULTIPLE_FACES", 0)
            attention_shift_count = event_counts.get(
                "ATTENTION_SHIFT",
                0,
            )

            rows.append({
                "attemptId": attempt.id,
                "studentId": attempt.student_id,
                "studentName": attempt.student.full_name,
                "score": attempt.score,
                "passed": attempt.passed,
                "completedAt": attempt.completed_at,
                "timeTaken": attempt.time_taken,
                "proctoringEnabled": attempt.quiz.proctoring_enabled,
                "sessionId": attempt.proctoring_session_id,
                "reviewStatus": attempt.proctoring_review_status,
                "reviewOutcome": attempt.proctoring_review_outcome,
                "serviceAvailable": service_available,
                "analysisFrameCount": frame_count,
                "totalDeviationEvents": total_events,
                "faceAbsenceCount": face_absence_count,
                "multipleFacesCount": multiple_faces_count,
                "attentionShiftCount": attention_shift_count,
                "attentionMaxDurationSeconds": round(max_duration, 2),
                "attentionDirections": [
                    {"direction": direction, "count": count}
                    for direction, count in sorted(
                        direction_counts.items(),
                        key=lambda item: (-item[1], item[0]),
                    )
                ],
            })

        rows.sort(
            key=lambda row: (
                -row["totalDeviationEvents"],
                row["studentName"].lower(),
            )
        )
        return Response({
            "totalAttempts": len(rows),
            "proctoredAttempts": sum(
                bool(row["sessionId"]) for row in rows
            ),
            "rows": rows,
            "disclaimer": (
                "Detected events are decision-support indicators. "
                "They do not prove cheating and require human review."
            ),
        })

    @action(detail=True, methods=["get"], url_path="results-csv")
    def results_csv(self, request, pk=None):
        quiz = self.get_object()
        if request.user.role not in (User.Role.TEACHER, User.Role.ADMIN):
            raise PermissionDenied("Only the quiz teacher or an admin can export results.")
        attempts = optimized_attempts().filter(quiz=quiz, completed_at__isnull=False)
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(["Étudiant", "Score", "Réussi", "Date", "Durée (min)"])
        for attempt in attempts:
            writer.writerow(
                [
                    attempt.student.full_name,
                    f"{attempt.score}%",
                    "Oui" if attempt.passed else "Non",
                    timezone.localtime(attempt.completed_at).strftime("%Y-%m-%d %H:%M"),
                    attempt.time_taken,
                ]
            )
        response["Content-Disposition"] = (
            f'attachment; filename="results-{slugify(quiz.title) or quiz.id}.csv"'
        )
        return response

    @action(detail=True, methods=["get"], url_path="attempts/pending")
    def pending_attempts(self, request, pk=None):
        quiz = self.get_object()
        if request.user.role != User.Role.TEACHER:
            raise PermissionDenied("Only the quiz teacher can review pending answers.")
        answers = (
            AttemptAnswer.objects.filter(
                attempt__quiz=quiz,
                attempt__completed_at__isnull=False,
                needs_review=True,
            )
            .select_related("attempt__student", "question")
            .prefetch_related("question__choices")
        )
        return Response(
            [
                {
                    "attemptId": answer.attempt_id,
                    "answerId": answer.id,
                    "studentName": answer.attempt.student.full_name,
                    "answer": AttemptReviewAnswerSerializer(answer).data,
                    "question": {
                        "text": answer.question.text,
                        "points": answer.question.points,
                        "modelAnswer": answer.question.model_answer,
                        "rubric": answer.question.rubric,
                    },
                }
                for answer in answers
            ]
        )


class MyAttemptsView(APIView):
    permission_classes = [IsAuthenticated, IsStudent]

    @extend_schema(responses={200: AttemptListSerializer(many=True)})
    def get(self, request):
        attempts = optimized_attempts().filter(
            student=request.user,
            completed_at__isnull=False,
        )
        quiz_id = request.query_params.get("quiz")
        if quiz_id:
            attempts = attempts.filter(quiz_id=quiz_id)
        return _paginated_attempt_response(self, request, attempts)


class TeacherAttemptsView(APIView):
    permission_classes = [IsAuthenticated, IsTeacher]

    @extend_schema(responses={200: AttemptListSerializer(many=True)})
    def get(self, request):
        attempts = optimized_attempts().filter(
            quiz__teacher=request.user,
            completed_at__isnull=False,
        )
        quiz_id = request.query_params.get("quiz")
        if quiz_id:
            attempts = attempts.filter(quiz_id=quiz_id)
        return _paginated_attempt_response(self, request, attempts)


def _paginated_attempt_response(view, request, queryset):
    from rest_framework.pagination import PageNumberPagination

    paginator = PageNumberPagination()
    paginator.page_size = 10
    page = paginator.paginate_queryset(queryset, request, view=view)
    serializer = AttemptListSerializer(
        page if page is not None else queryset,
        many=True,
        context={"request": request},
    )
    if page is not None:
        return paginator.get_paginated_response(serializer.data)
    return Response(serializer.data)


class SubmitAttemptView(APIView):
    permission_classes = [IsAuthenticated, IsStudent]

    @extend_schema(
        request=AttemptSubmitSerializer,
        responses={200: AttemptReviewSerializer},
    )
    @transaction.atomic
    def post(self, request, attempt_id):
        attempt = get_object_or_404(
            QuizAttempt.objects.select_for_update().select_related("quiz"),
            pk=attempt_id,
            student=request.user,
        )
        if attempt.completed_at is not None:
            return Response(
                {
                    "detail": "This attempt has already been submitted.",
                    "errors": {},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = AttemptSubmitSerializer(
            data=request.data,
            context={"attempt": attempt},
        )
        serializer.is_valid(raise_exception=True)
        attempt = serializer.save(completed_at=timezone.now())
        if attempt.proctoring_session_id:
            try:
                ProctoringService().close_session(
                    attempt.proctoring_session_id
                )
                attempt.proctoring_status = "closed"
                attempt.proctoring_closed_at = timezone.now()
            except ProctoringServiceError:
                attempt.proctoring_status = "close_failed"
            if (
                attempt.proctoring_review_status
                == QuizAttempt.ProctoringReviewStatus.NOT_REQUIRED
            ):
                attempt.proctoring_review_status = (
                    QuizAttempt.ProctoringReviewStatus.PENDING
                )
            attempt.save(
                update_fields=(
                    "proctoring_status",
                    "proctoring_closed_at",
                    "proctoring_review_status",
                )
            )
        return Response(
            AttemptReviewSerializer(
                attempt,
                context={"request": request},
            ).data
        )


class ProctoringFrameView(APIView):
    permission_classes = [IsAuthenticated, IsStudent]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, attempt_id):
        attempt = get_object_or_404(
            QuizAttempt.objects.select_related("quiz"),
            pk=attempt_id,
            student=request.user,
            completed_at__isnull=True,
        )
        ensure_attempt_proctoring(attempt)

        if not attempt.proctoring_session_id:
            return Response(
                {"detail": "No active proctoring session is associated with this attempt."},
                status=status.HTTP_404_NOT_FOUND,
            )

        frame = request.FILES.get("file")
        if frame is None:
            return Response(
                {"detail": "A frame file is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if frame.content_type not in {
            "image/jpeg",
            "image/png",
            "image/webp",
        }:
            return Response(
                {"detail": "Upload JPEG, PNG, or WEBP."},
                status=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            )

        if frame.size > 8 * 1024 * 1024:
            return Response(
                {"detail": "Frame exceeds 8 MB."},
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        try:
            result = ProctoringService().analyze_frame(
                attempt.proctoring_session_id,
                frame,
            )
        except ProctoringServiceError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(result)


class ProctoringReportView(APIView):
    permission_classes = [IsAuthenticated]

    def get_attempt(self, request, attempt_id):
        attempt = get_object_or_404(
            QuizAttempt.objects.select_related(
                "quiz",
                "quiz__teacher",
                "student",
                "proctoring_reviewed_by",
            ),
            pk=attempt_id,
        )

        if (
            request.user.role not in (User.Role.TEACHER, User.Role.ADMIN)
            or (
                request.user.role == User.Role.TEACHER
                and attempt.quiz.teacher_id != request.user.id
            )
        ):
            raise PermissionDenied(
                "Only the quiz instructor or an administrator can view this report."
            )

        return attempt

    def get(self, request, attempt_id):
        attempt = self.get_attempt(request, attempt_id)

        fastapi_report = {
            "session": None,
            "history": [],
            "events": [],
            "serviceAvailable": False,
            "serviceError": None,
        }

        if attempt.proctoring_session_id:
            service = ProctoringService()
            try:
                fastapi_report["session"] = service.get_session(
                    attempt.proctoring_session_id
                )
                fastapi_report["history"] = service.get_history(
                    attempt.proctoring_session_id,
                    limit=100,
                    offset=0,
                ).get("history", [])
                fastapi_report["events"] = service.get_events(
                    attempt.proctoring_session_id,
                    limit=100,
                    offset=0,
                ).get("events", [])
                fastapi_report["serviceAvailable"] = True
            except ProctoringServiceError as exc:
                fastapi_report["serviceError"] = str(exc)

        event_counts = {}
        attention_by_direction = {}
        attention_max_duration_seconds = 0.0
        source_statuses = {}

        if fastapi_report["serviceAvailable"]:
            for event in fastapi_report["events"]:
                event_type = str(event.get("event_type") or "UNKNOWN")
                event_counts[event_type] = event_counts.get(event_type, 0) + 1

                data = event.get("data")
                if isinstance(data, dict):
                    direction = data.get("direction")
                    if direction:
                        direction_key = str(direction).upper()
                        attention_by_direction[direction_key] = (
                            attention_by_direction.get(direction_key, 0) + 1
                        )

                    duration = data.get("duration_seconds")
                    if isinstance(duration, (int, float)):
                        attention_max_duration_seconds = max(
                            attention_max_duration_seconds,
                            float(duration),
                        )

            if isinstance(fastapi_report["session"], dict):
                source_status = (
                    fastapi_report["session"].get("source_status")
                    or {}
                )
                if isinstance(source_status, dict):
                    status = source_status.get("status")
                    if status:
                        source_statuses[str(status)] = 1

        deviation_summary = {
            "totalEvents": sum(event_counts.values()),
            "eventCounts": [
                {"type": event_type, "count": count}
                for event_type, count in sorted(
                    event_counts.items(),
                    key=lambda item: (-item[1], item[0]),
                )
            ],
            "attentionShiftCounts": [
                {"direction": direction, "count": count}
                for direction, count in sorted(
                    attention_by_direction.items(),
                    key=lambda item: (-item[1], item[0]),
                )
            ],
            "maxAttentionShiftSeconds": round(
                attention_max_duration_seconds,
                2,
            ),
            "analysisFrameCount": len(fastapi_report["history"]),
            "sourceStatus": (
                fastapi_report["session"].get("source_status")
                if isinstance(fastapi_report["session"], dict)
                else None
            ),
        }

        return Response({
            "attempt": {
                "id": attempt.id,
                "quizId": attempt.quiz_id,
                "quizTitle": attempt.quiz.title,
                "studentId": attempt.student_id,
                "studentName": attempt.student.full_name,
                "score": attempt.score,
                "passed": attempt.passed,
                "startedAt": attempt.started_at,
                "completedAt": attempt.completed_at,
                "timeTaken": attempt.time_taken,
            },
            "proctoring": {
                "enabled": attempt.quiz.proctoring_enabled,
                "required": attempt.quiz.proctoring_required,
                "sessionId": attempt.proctoring_session_id,
                "status": attempt.proctoring_status,
                "startedAt": attempt.proctoring_started_at,
                "closedAt": attempt.proctoring_closed_at,
                "reviewStatus": attempt.proctoring_review_status,
                "reviewOutcome": attempt.proctoring_review_outcome,
                "reviewNote": attempt.proctoring_review_note,
                "reviewedBy": (
                    attempt.proctoring_reviewed_by.full_name
                    if attempt.proctoring_reviewed_by
                    else None
                ),
                "reviewedAt": attempt.proctoring_reviewed_at,
            },
            "observed": fastapi_report,
            "deviationSummary": deviation_summary,
            "disclaimer": (
                "AI indicators are probabilistic decision support and not "
                "proof of academic misconduct."
            ),
        })

    def patch(self, request, attempt_id):
        attempt = self.get_attempt(request, attempt_id)
        outcome = str(request.data.get("outcome", "")).strip()
        note = str(request.data.get("note", "")).strip()

        if len(outcome) > 500:
            return Response(
                {"detail": "The review outcome exceeds 500 characters."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(note) > 5000:
            return Response(
                {"detail": "The review note exceeds 5000 characters."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not outcome:
            return Response(
                {"detail": "A human review outcome is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        attempt.proctoring_review_status = (
            QuizAttempt.ProctoringReviewStatus.REVIEWED
        )
        attempt.proctoring_review_outcome = outcome
        attempt.proctoring_review_note = note
        attempt.proctoring_reviewed_by = request.user
        attempt.proctoring_reviewed_at = timezone.now()
        attempt.save(
            update_fields=(
                "proctoring_review_status",
                "proctoring_review_outcome",
                "proctoring_review_note",
                "proctoring_reviewed_by",
                "proctoring_reviewed_at",
            )
        )

        return Response({
            "attemptId": attempt.id,
            "reviewStatus": attempt.proctoring_review_status,
            "reviewOutcome": attempt.proctoring_review_outcome,
            "reviewNote": attempt.proctoring_review_note,
            "reviewedBy": request.user.full_name,
            "reviewedAt": attempt.proctoring_reviewed_at,
        })


class ProctoringSourceStatusView(APIView):
    permission_classes = [IsAuthenticated, IsStudent]

    def post(self, request, attempt_id):
        attempt = get_object_or_404(
            QuizAttempt.objects.select_related("quiz"),
            pk=attempt_id,
            student=request.user,
            completed_at__isnull=True,
        )
        ensure_attempt_proctoring(attempt)

        if not attempt.proctoring_session_id:
            return Response(
                {"detail": "No active proctoring session is associated with this attempt."},
                status=status.HTTP_404_NOT_FOUND,
            )

        source_status = request.data.get("status")
        allowed_statuses = {
            "CAMERA_READY",
            "CAMERA_ERROR",
            "FRAME_RECEIVED",
            "STREAM_DISCONNECTED",
        }
        if source_status not in allowed_statuses:
            return Response(
                {"detail": "Invalid source status."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        message = str(request.data.get("message", ""))[:500]

        try:
            result = ProctoringService().update_source_status(
                attempt.proctoring_session_id,
                source_status,
                message,
            )
        except ProctoringServiceError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(result)


class RevisionPlanView(APIView):
    permission_classes = [IsAuthenticated, IsStudent]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai"

    @extend_schema(responses={200: RevisionPlanSerializer})
    def post(self, request, attempt_id):
        attempt = get_object_or_404(
            QuizAttempt.objects.select_related("quiz__course").filter(
                completed_at__isnull=False
            ),
            pk=attempt_id,
            student=request.user,
        )
        if attempt.score >= 50:
            return Response(
                {"detail": "Le plan de révision IA est réservé aux scores inférieurs à 50 %."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(generate_revision_plan(attempt))


class QuizGenerationView(APIView):
    permission_classes = [IsAuthenticated, IsTeacher]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai"

    @extend_schema(
        request=QuizGenerationRequestSerializer,
        responses={200: None},
    )
    def post(self, request):
        serializer = QuizGenerationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        draft, is_mock = generate_quiz_draft(request, serializer.validated_data)
        course_id = serializer.validated_data.get("course_id")
        if course_id is None and serializer.validated_data.get("lesson_ids"):
            from courses.models import Lesson

            course_id = Lesson.objects.filter(
                pk=serializer.validated_data["lesson_ids"][0]
            ).values_list("course_id", flat=True).first()
        result = {
            "title": draft["title"],
            "courseId": course_id,
            "creationMode": (
                Quiz.CreationMode.RAG
                if serializer.validated_data.get("document_ids")
                else Quiz.CreationMode.AI
            ),
            "questions": draft["questions"],
            "mock": is_mock,
        }
        return Response({"draft": result})


class TeacherAnswerOverrideView(APIView):
    permission_classes = [IsAuthenticated, IsTeacher]

    @extend_schema(
        request=TeacherAnswerOverrideSerializer,
        responses={200: AttemptReviewAnswerSerializer},
    )
    @transaction.atomic
    def patch(self, request, attempt_id, answer_id):
        answer = get_object_or_404(
            AttemptAnswer.objects.select_for_update().select_related(
                "attempt__quiz",
                "question",
                "selected_choice",
            ),
            pk=answer_id,
            attempt_id=attempt_id,
            attempt__quiz__teacher=request.user,
            attempt__completed_at__isnull=False,
        )
        serializer = TeacherAnswerOverrideSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        score = serializer.validated_data["score"]
        if score > answer.question.points:
            return Response(
                {
                    "detail": "La note ne peut pas dépasser les points de la question.",
                    "errors": {"score": ["La note dépasse le maximum autorisé."]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        answer.teacher_override_score = score
        answer.needs_review = False
        if "feedback" in serializer.validated_data:
            answer.ai_feedback = serializer.validated_data["feedback"]
        answer.save(
            update_fields=("teacher_override_score", "needs_review", "ai_feedback")
        )
        recalculate_attempt(answer.attempt)
        return Response(AttemptReviewAnswerSerializer(answer).data)


class ReportFraudView(APIView):
    permission_classes = [IsAuthenticated, IsStudent]

    @transaction.atomic
    def post(self, request, quiz_id):
        reason = request.data.get("reason", "copy")
        if reason not in ("copy", "tab_hidden", "fullscreen_exit"):
            return Response(
                {"detail": "Motif de signalement invalide."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        quiz = get_object_or_404(
            Quiz.objects.select_for_update()
            .select_related("teacher", "course")
            .filter(
                course__enrollments__student=request.user
            ),
            pk=quiz_id,
        )
        attempt = get_object_or_404(
            QuizAttempt.objects.select_for_update(),
            quiz=quiz,
            student=request.user,
            completed_at__isnull=True,
        )

        if reason != "copy" and not quiz.strict_mode:
            raise PermissionDenied("Le mode examen strict n'est pas activé pour ce quiz.")

        incident_descriptions = {
            "copy": "a tenté de copier le texte d'une question",
            "tab_hidden": "a quitté l'onglet du quiz",
            "fullscreen_exit": "a quitté le mode plein écran",
        }
        incident_description = incident_descriptions[reason]
        attempt_closed = quiz.strict_mode
        if attempt_closed:
            attempt.completed_at = timezone.now()
            attempt.time_taken = max(
                0,
                int((attempt.completed_at - attempt.started_at).total_seconds() // 60),
            )
            attempt.save(update_fields=("completed_at", "time_taken"))

        message = (
            f"L'étudiant {request.user.full_name} ({request.user.email}) "
            f"{incident_description} dans le quiz « {quiz.title} » "
            f"(cours : {quiz.course.title})."
        )
        if attempt_closed:
            message += " La tentative a été interrompue et enregistrée avec un score de 0."
        Notification.objects.create(
            user=quiz.teacher,
            title=(
                "Tentative de copie détectée"
                if reason == "copy"
                else "Incident du mode examen strict"
            ),
            message=message,
        )

        email_sent = True
        try:
            send_mail(
                subject=f"ALERTE : Incident sur « {quiz.title} »",
                message=(
                    f"Bonjour {quiz.teacher.full_name},\n\n"
                    f"{message}\n\n"
                    "L'alerte est également disponible dans vos notifications EduLearn.\n\n"
                    "Cordialement,\nEduLearn."
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[quiz.teacher.email],
                fail_silently=False,
            )
        except Exception:
            logger.exception("Échec de l'envoi de l'email de fraude pour le quiz %s", quiz.id)
            email_sent = False

        return Response(
            {
                "detail": (
                    (
                        "Incident signalé à l'enseignant. La tentative a été "
                        "interrompue et enregistrée avec un score de 0."
                        if attempt_closed
                        else "Tentative de copie signalée à l'enseignant."
                    )
                    if email_sent
                    else "Le signalement est enregistré dans les notifications de l'enseignant, "
                    "mais l'e-mail n'a pas pu être envoyé."
                ),
                "emailSent": email_sent,
                "attemptClosed": attempt_closed,
            },
            status=status.HTTP_200_OK,
        )