import logging
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import (
    ensure_vendor_access,
    get_current_user,
    require_roles,
)
from app.models.document import Document
from app.models.invoice import Invoice
from app.models.user import User
from app.schemas.document import DocumentResponse
from app.services.storage import (
    delete_file,
    download_file_bytes,
    upload_file_bytes,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Documents"])


MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

ALLOWED_FILES = {
    ".pdf": {"application/pdf"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
}

ALLOWED_DOCUMENT_TYPES = {
    "invoice",
    "purchase_order",
    "receipt",
    "supporting_document",
}


def get_authorized_invoice(
    invoice_id: int,
    current_user: User,
    db: Session,
) -> Invoice:
    invoice = db.get(
        Invoice,
        invoice_id,
    )

    if not invoice:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found",
        )

    ensure_vendor_access(
        current_user,
        invoice.vendor_id,
        invoice.nonprofit_id,
    )

    return invoice


@router.post(
    "/api/invoices/{invoice_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    invoice_id: int,
    document_type: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_authorized_invoice(
        invoice_id,
        current_user,
        db,
    )

    if document_type not in ALLOWED_DOCUMENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid document type. "
                "Allowed types: invoice, purchase_order, "
                "receipt, supporting_document"
            ),
        )

    original_filename = Path(
        file.filename or ""
    ).name

    if not original_filename:
        raise HTTPException(
            status_code=400,
            detail="File must have a filename",
        )

    extension = Path(
        original_filename
    ).suffix.lower()

    if extension not in ALLOWED_FILES:
        raise HTTPException(
            status_code=415,
            detail=(
                "Unsupported file type. "
                "Only PDF, PNG, JPG, and JPEG are allowed"
            ),
        )

    if file.content_type not in ALLOWED_FILES[extension]:
        raise HTTPException(
            status_code=415,
            detail=(
                "File extension and content type "
                "do not match"
            ),
        )

    try:
        file_bytes = await file.read(
            MAX_FILE_SIZE + 1
        )
    finally:
        await file.close()

    file_size = len(
        file_bytes
    )

    if file_size == 0:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty",
        )

    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=(
                "File is too large. "
                "Maximum size is 10 MB"
            ),
        )

    stored_filename = (
        f"invoices/{invoice_id}/"
        f"{uuid4().hex}{extension}"
    )

    try:
        upload_file_bytes(
            object_path=stored_filename,
            data=file_bytes,
            content_type=file.content_type,
        )

    except Exception as exc:
        logger.exception(
            "Document storage upload failed: %s",
            exc,
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "Unable to store document. "
                "Please try again."
                ),
        ) from exc

    document = Document(
        invoice_id=invoice_id,
        uploaded_by_user_id=current_user.id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        document_type=document_type,
        content_type=file.content_type,
        file_size=file_size,
        verification_status="pending",
    )

    try:
        db.add(document)
        db.commit()
        db.refresh(document)

    except Exception:
        db.rollback()

        try:
            delete_file(
                stored_filename
            )
        except Exception:
            pass

        raise

    return document


@router.get(
    "/api/invoices/{invoice_id}/documents",
    response_model=list[DocumentResponse],
)
def list_documents(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_authorized_invoice(
        invoice_id,
        current_user,
        db,
    )

    query = (
        select(Document)
        .where(
            Document.invoice_id
            == invoice_id
        )
        .order_by(
            Document.id.desc()
        )
    )

    return db.scalars(
        query
    ).all()


@router.get(
    "/api/documents/{document_id}/download",
)
def download_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = db.get(
        Document,
        document_id,
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    get_authorized_invoice(
        document.invoice_id,
        current_user,
        db,
    )

    try:
        file_bytes = download_file_bytes(
            document.stored_filename
        )

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=(
                "Stored document file not found"
            ),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Unable to retrieve stored document"
            ),
        ) from exc

    return Response(
        content=file_bytes,
        media_type=document.content_type,
        headers={
            "Content-Disposition": (
                "attachment; "
                f'filename="{document.original_filename}"'
            )
        },
    )


@router.delete(
    "/api/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            "vendor",
            "staff",
            "manager",
            "admin",
        )
    ),
):
    document = db.get(
        Document,
        document_id,
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    get_authorized_invoice(
        document.invoice_id,
        current_user,
        db,
    )

    stored_filename = (
        document.stored_filename
    )

    db.delete(document)
    db.commit()

    try:
        delete_file(
            stored_filename
        )
    except Exception:
        # Metadata deletion should still succeed
        # for stale records whose physical file
        # has already disappeared.
        pass