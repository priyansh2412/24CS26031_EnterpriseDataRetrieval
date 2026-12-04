import shutil
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db, init_db
from app.core.security import current_user, require_permission
from app.models import Chunk, Document, DocumentVersion, Source, User
from app.schemas import IngestionResponse
from app.services.ingestion_service import (
    ingest_document_file,
    ingest_from_drive_link,
)
from app.services.qdrant_service import ensure_collection, get_qdrant_client

router = APIRouter(
    prefix="/api/ingestion",
    tags=["Ingestion"]
)


def _is_system_admin(user: User) -> bool:
    role_val = user.role.value if hasattr(user.role, "value") else str(user.role or "employee")
    return user.email == "system@gmailexample.com" or (role_val == "admin" and getattr(user, "rank_level", 5) == 0)


class IngestExistingRequest(BaseModel):
    filename: str


class IngestDriveRequest(BaseModel):
    drive_link: str
    tenant_id: str | None = None
    project_id: str | None = None


@router.post(
    "/upload",
    response_model=IngestionResponse
)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("documents:manage")),
):
    if not file.filename:
        return IngestionResponse(
            status="error",
            message="Filename is required."
        )

    eff_tenant = str(user.tenant_id or settings.default_tenant_id)
    incoming_dir = settings.incoming_path
    incoming_dir.mkdir(parents=True, exist_ok=True)

    clean_filename = Path(file.filename).name
    safe_name = f"{uuid.uuid4().hex[:8]}_{clean_filename}"
    file_path = incoming_dir / safe_name

    with open(file_path, "wb") as output:
        shutil.copyfileobj(file.file, output)

    try:
        result = ingest_document_file(file_path, db, tenant_id=eff_tenant, source_type="upload")
        return IngestionResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/ingest-file",
    response_model=IngestionResponse
)
def ingest_existing_file(
    request: IngestExistingRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("documents:manage")),
):
    eff_tenant = str(user.tenant_id or settings.default_tenant_id)
    clean_name = Path(request.filename).name
    if clean_name != request.filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    incoming_dir = settings.incoming_path.resolve()
    data_dir = settings.data_path.resolve()
    file_path = (incoming_dir / clean_name).resolve()
    if not file_path.is_relative_to(incoming_dir) or not file_path.exists():
        file_path = (data_dir / clean_name).resolve()
        if not file_path.is_relative_to(data_dir):
            raise HTTPException(status_code=400, detail="Invalid file path.")

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail=f"File '{clean_name}' not found.")

    try:
        result = ingest_document_file(file_path, db, tenant_id=eff_tenant, source_type="local")
        return IngestionResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/drive",
    response_model=IngestionResponse
)
def ingest_google_drive(
    request: IngestDriveRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("documents:manage")),
):
    """
    Ingests a file or folder from a Google Drive URL scoped to the caller's tenant.
    """
    if not request.drive_link or not request.drive_link.strip():
        raise HTTPException(status_code=400, detail="Google Drive link is required.")

    eff_tenant = (
        request.tenant_id
        if (_is_system_admin(user) and request.tenant_id)
        else str(user.tenant_id or settings.default_tenant_id)
    )
    try:
        result = ingest_from_drive_link(
            drive_link_or_id=request.drive_link.strip(),
            db=db,
            tenant_id=eff_tenant,
            project_id=request.project_id
        )
        return IngestionResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Google Drive ingestion failed: {str(e)}")


@router.post("/reset")
def reset_all_data(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """Wipes all documents and chunks from PostgreSQL and resets Qdrant collection (System Super-Admin only)."""
    if not _is_system_admin(user):
        raise HTTPException(status_code=403, detail="System Super-Admin privileges required.")
    try:
        db.query(Chunk).delete()
        db.query(DocumentVersion).delete()
        db.query(Document).delete()
        db.query(Source).delete()
        db.commit()

        client = get_qdrant_client()
        try:
            client.delete_collection(settings.qdrant_collection)
        except Exception:
            pass

        ensure_collection()
        return {
            "status": "success",
            "message": "All document chunks, relational records, and vector points have been completely reset."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/files")
def list_incoming_files(user: User = Depends(require_permission("documents:manage"))):
    """List all available document files in data/incoming."""
    incoming_dir = settings.incoming_path
    if not incoming_dir.exists():
        return {"files": []}

    files = []
    for f in incoming_dir.glob("*"):
        if f.is_file():
            files.append({
                "name": f.name,
                "size_kb": round(f.stat().st_size / 1024, 2)
            })
    return {"files": files}


@router.get("/documents")
def list_ingested_documents(
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("documents:view")),
):
    """List documents stored in PostgreSQL scoped to caller's enterprise tenant."""
    try:
        eff_tenant = str(user.tenant_id or settings.default_tenant_id)
        query = db.query(Document)
        if not _is_system_admin(user):
            query = query.filter(Document.tenant_id == eff_tenant)
        docs = query.order_by(Document.created_at.desc()).all()
        return {
            "documents": [
                {
                    "id": str(d.id),
                    "name": d.name,
                    "created_at": str(d.created_at),
                    "chunks": d.chunk_count,
                    "status": d.status,
                    "source": d.source,
                    "web_view_link": d.web_view_link,
                    "acl_version": d.acl_version
                }
                for d in docs
            ]
        }
    except Exception as e:
        return {"documents": [], "error": str(e)}