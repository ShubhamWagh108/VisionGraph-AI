from datetime import datetime
from app.observability.logger import get_structured_logger
from app.utils.config import get_config

audit_log = get_structured_logger("audit")

class AuditLogger:
    @staticmethod
    def log_action(user: str, action: str, resource: str, details: dict = None):
        if not get_config().enable_audit_logs:
            return
            
        payload = {
            "timestamp": datetime.utcnow().isoformat(),
            "user": user,
            "action": action,
            "resource": resource,
            "details": details or {}
        }
        audit_log.info("audit_event", **payload)
