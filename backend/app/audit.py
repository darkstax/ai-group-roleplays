"""Security audit logging for authentication events."""
import logging

_audit = logging.getLogger("security.audit")


def audit_event(event: str, *, user_id: int | str = "-", ip: str = "-", detail: str = "", success: bool = True):
    """Log a security-relevant event in structured format."""
    status = "OK" if success else "FAIL"
    _audit.info(
        "SECURITY %s | event=%s | user=%s | ip=%s | %s",
        status, event, user_id, ip, detail,
    )
