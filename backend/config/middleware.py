import contextvars
import logging
import re
import uuid

request_id_var = contextvars.ContextVar("request_id", default="-")
_POLA_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class RequestIDMiddleware:
    """Pakai X-Request-ID yang aman atau buat baru; kirim balik di header respons."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        dikirim = (request.headers.get("X-Request-ID") or "").strip()
        rid = dikirim if _POLA_ID.fullmatch(dikirim) else uuid.uuid4().hex
        token = request_id_var.set(rid)
        try:
            response = self.get_response(request)
            response["X-Request-ID"] = rid
            return response
        finally:
            request_id_var.reset(token)


class RequestIDFilter(logging.Filter):
    def filter(self, record):
        record.request_id = request_id_var.get()
        return True
