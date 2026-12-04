from collections import Counter
import json
from sqlalchemy import func
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.core.security import current_user, require_permission
from app.models import Document, QueryLog, Team, TeamChatMessage, TeamMember, User
from app.services.acl_service import verify_document_access

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/overview")
def overview(db: Session = Depends(get_db), _: User = Depends(require_permission("analytics:view"))):
    popular_queries = db.query(QueryLog.query, func.count(QueryLog.id).label("count")).group_by(QueryLog.query).order_by(func.count(QueryLog.id).desc()).limit(10).all()
    return {"document_count": db.query(func.count(Document.id)).scalar(), "ready_documents": db.query(func.count(Document.id)).filter(Document.status == "ready").scalar(), "query_count": db.query(func.count(QueryLog.id)).scalar(), "popular_queries": [{"query": query, "count": count} for query, count in popular_queries]}


@router.get("/employee-overview")
def employee_overview(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """
    Returns real, ACL-scoped document and question metrics for the authenticated
    employee's tenant and teams without exposing restricted queries or admin telemetry.
    """
    eff_tenant = str(user.tenant_id or settings.default_tenant_id)

    docs = (
        db.query(Document)
        .filter(
            Document.tenant_id == eff_tenant,
            Document.source.notin_(["temp_user", "temp_team"]),
        )
        .order_by(Document.created_at.desc())
        .all()
    )
    accessible_docs = [doc for doc in docs if verify_document_access(db, user, doc.id)]
    accessible_doc_ids = {str(doc.id) for doc in accessible_docs}
    ready_documents = sum(1 for doc in accessible_docs if doc.status == "ready")

    member_team_rows = db.query(TeamMember.team_id).filter(TeamMember.user_id == user.id).all()
    created_team_rows = db.query(Team.id).filter(Team.created_by_id == user.id).all()
    user_team_ids = {row[0] for row in member_team_rows} | {row[0] for row in created_team_rows}

    tenant_logs = (
        db.query(QueryLog)
        .filter((QueryLog.tenant_id == eff_tenant) | (QueryLog.tenant_id.is_(None)))
        .order_by(QueryLog.created_at.desc())
        .all()
    )

    visible_queries: list[str] = []
    for log in tenant_logs:
        q_text = (log.query or "").strip()
        if not q_text:
            continue

        if log.user_id == user.id:
            visible_queries.append(q_text)
            continue

        if log.team_id is not None and log.team_id not in user_team_ids:
            continue
        if (log.response or "").strip().lower() == "you can not access this information.":
            continue

        try:
            doc_ids = [str(d) for d in json.loads(log.retrieved_document_ids or "[]")]
        except Exception:
            doc_ids = []

        if doc_ids and all(did in accessible_doc_ids for did in doc_ids):
            visible_queries.append(q_text)

    if user_team_ids:
        team_ai_msgs = (
            db.query(TeamChatMessage)
            .filter(
                TeamChatMessage.team_id.in_(list(user_team_ids)),
                TeamChatMessage.message_type == "ai",
            )
            .order_by(TeamChatMessage.created_at.desc())
            .all()
        )
        for msg in team_ai_msgs:
            q_text = (msg.message or "").strip()
            if q_text:
                visible_queries.append(q_text)

    counts: Counter[str] = Counter()
    canonical_text: dict[str, str] = {}
    for q in visible_queries:
        norm = q.lower()
        counts[norm] += 1
        if norm not in canonical_text:
            canonical_text[norm] = q

    popular_queries = [
        {"query": canonical_text[norm], "count": count}
        for norm, count in counts.most_common(10)
    ]

    return {
        "document_count": len(accessible_docs),
        "ready_documents": ready_documents,
        "query_count": len(visible_queries),
        "popular_queries": popular_queries,
        "accessible_documents": [
            {"id": str(doc.id), "name": doc.name, "status": doc.status}
            for doc in accessible_docs[:6]
        ],
    }

