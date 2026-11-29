from core.errors import DomainError
from domain.profiles import measure_profile


def run(conn, kind, payload):
    if kind == "loop_profile":
        return measure_profile(conn, payload["room"], payload["revision"])
    raise DomainError(400, "Unsupported task kind")
