import json
from sqlalchemy.orm import Session
from app.models import AuditLog, Document, Role, User

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": {"chat", "documents:view", "documents:manage", "documents:access", "analytics:view", "users:manage", "audit:view"},
    "hr": {"chat", "documents:view", "documents:access"},
    "finance": {"chat", "documents:view", "documents:access"},
    "manager": {"chat", "documents:view", "documents:access", "analytics:view"},
    "employee": {"chat", "documents:view"},
    "user": {"chat", "documents:view"},
    "guest": {"chat"},
}


def has_permission(user: User, permission: str) -> bool:
    role_k = user.role.value if hasattr(user.role, "value") else str(user.role or "employee").lower()
    return permission in ROLE_PERMISSIONS.get(role_k, set()) or role_k == "admin"


def document_is_available_to(user: User, document: Document) -> bool:
    role_val = user.role.value if hasattr(user.role, "value") else str(user.role or "employee").lower()
    role_k = (getattr(user, "role_key", None) or role_val).lower()
    if role_val == "admin" or user.rank_level == 1:
        return True
    try:
        allowed_roles = {str(r).strip().lower() for r in json.loads(document.access_roles or "[]")}
    except json.JSONDecodeError:
        allowed_roles = set()
    return role_k in allowed_roles or (role_val != "employee" and role_val in allowed_roles)


def log_access(
    db: Session,
    user: User | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    detail: str | None = None,
    channel: str = "web"
) -> None:
    try:
        db.add(
            AuditLog(
                user_id=user.id if user else None,
                tenant_id=user.tenant_id if user and hasattr(user, "tenant_id") else None,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                severity="INFO",
                detail=detail,
                channel=channel
            )
        )
    except Exception as e:
        print(f"Audit log warning: {e}")

