import json
import logging
from urllib import error, request

from django.conf import settings
from django.utils import timezone


logger = logging.getLogger(__name__)


class ProctoringServiceError(Exception):
    pass


class ProctoringService:
    def __init__(self):
        self.base_url = settings.PROCTORING_API_URL.rstrip("/")
        self.api_key = settings.PROCTORING_API_KEY
        self.timeout = settings.PROCTORING_TIMEOUT_SECONDS

    def _headers(self):
        return {
            "X-API-Key": self.api_key,
            "Accept": "application/json",
        }

    def _request(self, method, path, payload=None, timeout=None):
        if not self.api_key:
            raise ProctoringServiceError(
                "PROCTORING_API_KEY is not configured."
            )

        url = f"{self.base_url}{path}"
        data = None
        headers = self._headers()

        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = request.Request(
            url,
            data=data,
            headers=headers,
            method=method,
        )

        try:
            with request.urlopen(
                req,
                timeout=timeout or self.timeout,
            ) as response:
                body = response.read()
                return json.loads(body.decode("utf-8")) if body else {}
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            logger.warning(
                "FastAPI proctoring request failed: status=%s path=%s",
                exc.code,
                path,
            )
            raise ProctoringServiceError(
                f"Proctoring service returned HTTP {exc.code}: {body}"
            ) from exc
        except (error.URLError, TimeoutError, OSError) as exc:
            logger.warning(
                "FastAPI proctoring request unavailable: path=%s",
                path,
            )
            raise ProctoringServiceError(
                "Proctoring service is unavailable."
            ) from exc

    def create_session(self, attempt):
        return self._request(
            "POST",
            "/integration/v1/sessions",
            {
                "student_id": str(attempt.student_id),
                "exam_id": str(attempt.quiz_id),
                "attempt_id": str(attempt.id),
            },
        )

    def close_session(self, session_id):
        return self._request(
            "POST",
            f"/integration/v1/sessions/{session_id}/close",
            {},
        )

    def analyze_frame(self, session_id, frame):
        import uuid

        boundary = f"----edulearn-{uuid.uuid4().hex}"
        filename = getattr(frame, "name", "frame.jpg") or "frame.jpg"
        content_type = getattr(frame, "content_type", "image/jpeg")
        body = bytearray()

        body.extend(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="file"; '
                f'filename="{filename}"\r\n'
                f"Content-Type: {content_type}\r\n\r\n"
            ).encode("utf-8")
        )
        body.extend(frame.read())
        body.extend(f"\r\n--{boundary}--\r\n".encode("utf-8"))

        url = (
            f"{self.base_url}"
            f"/integration/v1/sessions/{session_id}/analyze"
        )
        req = request.Request(
            url,
            data=bytes(body),
            headers={
                **self._headers(),
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            },
            method="POST",
        )

        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            body_text = exc.read().decode("utf-8", errors="replace")
            raise ProctoringServiceError(
                f"Proctoring frame returned HTTP {exc.code}: {body_text}"
            ) from exc
        except (error.URLError, TimeoutError, OSError) as exc:
            raise ProctoringServiceError(
                "Proctoring service is unavailable."
            ) from exc

    def update_source_status(self, session_id, status, message=""):
        return self._request(
            "POST",
            f"/integration/v1/sessions/{session_id}/source-status",
            {
                "status": status,
                "message": message,
            },
        )

    def get_session(self, session_id):
        return self._request(
            "GET",
            f"/integration/v1/sessions/{session_id}",
        )

    def get_history(self, session_id, limit=100, offset=0):
        return self._request(
            "GET",
            (
                f"/integration/v1/sessions/{session_id}/history"
                f"?limit={limit}&offset={offset}"
            ),
        )

    def get_events(self, session_id, limit=100, offset=0):
        return self._request(
            "GET",
            (
                f"/integration/v1/sessions/{session_id}/events"
                f"?limit={limit}&offset={offset}"
            ),
        )
