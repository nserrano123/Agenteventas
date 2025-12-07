"""
FastAPI application for admin panel API endpoints.

This module provides:
- Admin panel API endpoints for context management
- CORS configuration for frontend access
- Authentication middleware for admin operations
- File upload handling
- Document management endpoints

Validates:
    Requirements 21.1, 21.2, 21.3, 21.4, 21.5
"""

import logging
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Optional
from uuid import UUID

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Security,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from context_manager import get_context_processor
from database import get_supabase_client

logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Sales Voice Agent Admin API",
    description="Admin panel API for managing context documents and viewing opportunities",
    version="1.0.0",
)

# Configure CORS for admin panel
# In production, replace with specific frontend domain
ALLOWED_ORIGINS = os.getenv(
    "ADMIN_PANEL_ORIGINS",
    "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000",
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()

# Admin authentication token (in production, use proper auth service)
ADMIN_TOKEN = os.getenv("ADMIN_API_TOKEN", "dev-admin-token-change-in-production")


# Pydantic models for request/response
class DocumentMetadata(BaseModel):
    """Metadata for a context document."""

    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)
    category: str = Field(default="general", max_length=50)


class DocumentResponse(BaseModel):
    """Response model for document operations."""

    id: str
    title: str
    description: Optional[str]
    category: str
    filename: str
    file_size: Optional[int]
    file_type: Optional[str]
    uploaded_by: Optional[str]
    created_at: str
    updated_at: str
    status: str
    version: int


class DocumentUploadResponse(BaseModel):
    """Response model for document upload."""

    document_id: str
    status: str
    message: str


class DocumentUpdateRequest(BaseModel):
    """Request model for document updates."""

    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)
    category: Optional[str] = Field(None, max_length=50)


class ErrorResponse(BaseModel):
    """Error response model."""

    error: str
    detail: Optional[str] = None


# Authentication dependency
async def verify_admin_token(
    credentials: HTTPAuthorizationCredentials = Security(security),
) -> str:
    """
    Verify admin authentication token.

    Args:
        credentials: HTTP Bearer token credentials

    Returns:
        Admin user ID (for now, just returns "admin")

    Raises:
        HTTPException: If token is invalid

    Validates:
        Requirements 21.1
    """
    if credentials.credentials != ADMIN_TOKEN:
        logger.warning(
            "Invalid admin token attempt",
            extra={"token_prefix": credentials.credentials[:10]},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return "admin"  # In production, return actual user ID from token


# Type alias for dependency injection
AdminUser = Annotated[str, Depends(verify_admin_token)]


# Helper to get admin user (for endpoints that don't use the type alias)
def get_admin_user(
    credentials: HTTPAuthorizationCredentials = Security(security),
) -> str:
    """Get admin user from token."""
    return verify_admin_token(credentials)


# Health check endpoint
@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint.

    Returns:
        Status information
    """
    supabase = get_supabase_client()
    db_healthy = await supabase.health_check()

    return {
        "status": "healthy" if db_healthy else "degraded",
        "database": "connected" if db_healthy else "disconnected",
        "timestamp": datetime.utcnow().isoformat(),
    }


# Root endpoint
@app.get("/", tags=["Root"])
async def root():
    """
    Root endpoint with API information.

    Returns:
        API information
    """
    return {
        "name": "Sales Voice Agent Admin API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }


# Context management endpoints
@app.post(
    "/api/admin/context/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Context Management"],
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        400: {"model": ErrorResponse, "description": "Bad Request"},
        500: {"model": ErrorResponse, "description": "Internal Server Error"},
    },
)
async def upload_context_document(
    file: UploadFile = File(..., description="Document file to upload"),
    title: str = Form(..., description="Document title"),
    description: Optional[str] = Form(None, description="Document description"),
    category: str = Form("general", description="Document category"),
    current_user: AdminUser = None,
):
    """
    Upload and process a context document.

    This endpoint:
    1. Validates the uploaded file
    2. Saves it temporarily
    3. Processes it with ContextDocumentProcessor
    4. Stores metadata in Supabase
    5. Returns the document ID

    Supported file types: PDF, DOCX, TXT, MD

    Args:
        file: The uploaded file
        title: Document title
        description: Optional document description
        category: Document category (default: "general")
        current_user: Authenticated admin user

    Returns:
        DocumentUploadResponse with document_id and status

    Raises:
        HTTPException: If file type is unsupported or processing fails

    Validates:
        Requirements 21.2
    """
    logger.info(
        "Document upload request received",
        extra={
            "filename": file.filename,
            "content_type": file.content_type,
            "title": title,
            "category": category,
            "user": current_user,
        },
    )

    # Validate file type
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required",
        )

    file_ext = Path(file.filename).suffix.lower()
    supported_extensions = [".pdf", ".docx", ".txt", ".md"]

    if file_ext not in supported_extensions:
        logger.warning(
            f"Unsupported file type: {file_ext}",
            extra={"file_name": file.filename, "extension": file_ext},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type: {file_ext}. Supported types: {', '.join(supported_extensions)}",
        )

    # Save file temporarily
    temp_file = None
    try:
        # Create temporary file
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=file_ext
        ) as temp_file:
            # Read and write file content
            content = await file.read()
            temp_file.write(content)
            temp_file_path = temp_file.name

        file_size = len(content)

        logger.info(
            f"File saved temporarily: {temp_file_path}",
            extra={"file_size": file_size, "filename": file.filename},
        )

        # Process document with ContextDocumentProcessor
        processor = get_context_processor()

        metadata = {
            "title": title,
            "description": description,
            "category": category,
            "filename": file.filename,
            "file_type": file_ext,
            "uploaded_by": current_user,
            "uploaded_at": datetime.utcnow().isoformat(),
        }

        doc_id = await processor.process_document(
            file_path=temp_file_path,
            metadata=metadata,
        )

        # Store document metadata in Supabase
        supabase = get_supabase_client()

        document_data = {
            "id": doc_id,
            "title": title,
            "description": description,
            "category": category,
            "filename": file.filename,
            "file_size": file_size,
            "file_type": file_ext,
            "uploaded_by": current_user,
            "status": "active",
            "version": 1,
        }

        await supabase.execute_with_retry(
            lambda: supabase.client.table("context_documents")
            .insert(document_data)
            .execute()
        )

        logger.info(
            "Document uploaded and processed successfully",
            extra={
                "document_id": doc_id,
                "filename": file.filename,
                "file_size": file_size,
            },
        )

        return DocumentUploadResponse(
            document_id=doc_id,
            status="processed",
            message=f"Document '{title}' uploaded and processed successfully",
        )

    except ValueError as e:
        logger.error(
            f"Validation error during upload: {e}",
            extra={"filename": file.filename, "error": str(e)},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    except Exception as e:
        logger.error(
            f"Failed to upload document: {e}",
            extra={
                "filename": file.filename,
                "error_type": type(e).__name__,
                "error": str(e),
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process document: {str(e)}",
        )

    finally:
        # Clean up temporary file
        if temp_file and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
                logger.debug(f"Temporary file deleted: {temp_file_path}")
            except Exception as e:
                logger.warning(
                    f"Failed to delete temporary file: {e}",
                    extra={"temp_file": temp_file_path},
                )


@app.get(
    "/api/admin/context/documents",
    response_model=list[DocumentResponse],
    tags=["Context Management"],
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        500: {"model": ErrorResponse, "description": "Internal Server Error"},
    },
)
async def list_context_documents(
    category: Optional[str] = None,
    status_filter: Optional[str] = None,
    current_user: AdminUser = None,
):
    """
    List all context documents with optional filtering.

    This endpoint queries all documents from Supabase and returns them
    with metadata. Supports filtering by category and status.

    Args:
        category: Optional category filter
        status_filter: Optional status filter (active, archived, deleted)
        current_user: Authenticated admin user

    Returns:
        List of DocumentResponse objects

    Raises:
        HTTPException: If query fails

    Validates:
        Requirements 21.3
    """
    logger.info(
        "List documents request received",
        extra={
            "category": category,
            "status_filter": status_filter,
            "user": current_user,
        },
    )

    try:
        supabase = get_supabase_client()

        # Build query
        query = supabase.client.table("context_documents").select("*")

        # Apply filters
        if category:
            query = query.eq("category", category)

        if status_filter:
            query = query.eq("status", status_filter)
        else:
            # By default, only show active documents
            query = query.eq("status", "active")

        # Order by creation date (newest first)
        query = query.order("created_at", desc=True)

        # Execute query
        result = await supabase.execute_with_retry(lambda: query.execute())

        documents = []
        for doc in result.data:
            documents.append(
                DocumentResponse(
                    id=doc["id"],
                    title=doc["title"],
                    description=doc.get("description"),
                    category=doc["category"],
                    filename=doc["filename"],
                    file_size=doc.get("file_size"),
                    file_type=doc.get("file_type"),
                    uploaded_by=doc.get("uploaded_by"),
                    created_at=doc["created_at"],
                    updated_at=doc["updated_at"],
                    status=doc["status"],
                    version=doc["version"],
                )
            )

        logger.info(
            f"Retrieved {len(documents)} documents",
            extra={
                "count": len(documents),
                "category": category,
                "status_filter": status_filter,
            },
        )

        return documents

    except Exception as e:
        logger.error(
            f"Failed to list documents: {e}",
            extra={
                "error_type": type(e).__name__,
                "error": str(e),
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve documents: {str(e)}",
        )


@app.delete(
    "/api/admin/context/documents/{document_id}",
    status_code=status.HTTP_200_OK,
    tags=["Context Management"],
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        404: {"model": ErrorResponse, "description": "Document not found"},
        500: {"model": ErrorResponse, "description": "Internal Server Error"},
    },
)
async def delete_context_document(
    document_id: str,
    current_user: AdminUser = None,
):
    """
    Delete a context document and all its embeddings.

    This endpoint:
    1. Deletes all embeddings associated with the document
    2. Deletes the document metadata from Supabase

    Args:
        document_id: UUID of the document to delete
        current_user: Authenticated admin user

    Returns:
        Success message

    Raises:
        HTTPException: If document not found or deletion fails

    Validates:
        Requirements 21.4
    """
    logger.info(
        "Delete document request received",
        extra={"document_id": document_id, "user": current_user},
    )

    try:
        # Validate UUID format
        try:
            UUID(document_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid document ID format",
            )

        supabase = get_supabase_client()

        # Check if document exists
        result = await supabase.execute_with_retry(
            lambda: supabase.client.table("context_documents")
            .select("id, title")
            .eq("id", document_id)
            .execute()
        )

        if not result.data:
            logger.warning(
                f"Document not found: {document_id}",
                extra={"document_id": document_id},
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document not found: {document_id}",
            )

        document_title = result.data[0]["title"]

        # Delete embeddings using ContextDocumentProcessor
        processor = get_context_processor()
        await processor.delete_document(document_id)

        # Delete document metadata
        await supabase.execute_with_retry(
            lambda: supabase.client.table("context_documents")
            .delete()
            .eq("id", document_id)
            .execute()
        )

        logger.info(
            "Document deleted successfully",
            extra={
                "document_id": document_id,
                "title": document_title,
                "user": current_user,
            },
        )

        return {
            "status": "deleted",
            "message": f"Document '{document_title}' deleted successfully",
            "document_id": document_id,
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.error(
            f"Failed to delete document: {e}",
            extra={
                "document_id": document_id,
                "error_type": type(e).__name__,
                "error": str(e),
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete document: {str(e)}",
        )


@app.put(
    "/api/admin/context/documents/{document_id}",
    response_model=DocumentResponse,
    tags=["Context Management"],
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        404: {"model": ErrorResponse, "description": "Document not found"},
        400: {"model": ErrorResponse, "description": "Bad Request"},
        500: {"model": ErrorResponse, "description": "Internal Server Error"},
    },
)
async def update_context_document(
    document_id: str,
    file: Optional[UploadFile] = File(None, description="New document file (optional)"),
    title: Optional[str] = Form(None, description="Updated title"),
    description: Optional[str] = Form(None, description="Updated description"),
    category: Optional[str] = Form(None, description="Updated category"),
    current_user: AdminUser = None,
):
    """
    Update a context document's metadata and optionally reprocess content.

    This endpoint:
    1. Updates document metadata (title, description, category)
    2. If a new file is provided, reprocesses the document and updates embeddings
    3. Increments version number if content changed

    Args:
        document_id: UUID of the document to update
        file: Optional new document file
        title: Optional updated title
        description: Optional updated description
        category: Optional updated category
        current_user: Authenticated admin user

    Returns:
        Updated DocumentResponse

    Raises:
        HTTPException: If document not found or update fails

    Validates:
        Requirements 21.5
    """
    logger.info(
        "Update document request received",
        extra={
            "document_id": document_id,
            "has_file": file is not None,
            "user": current_user,
        },
    )

    try:
        # Validate UUID format
        try:
            UUID(document_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid document ID format",
            )

        supabase = get_supabase_client()

        # Check if document exists
        result = await supabase.execute_with_retry(
            lambda: supabase.client.table("context_documents")
            .select("*")
            .eq("id", document_id)
            .execute()
        )

        if not result.data:
            logger.warning(
                f"Document not found: {document_id}",
                extra={"document_id": document_id},
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document not found: {document_id}",
            )

        existing_doc = result.data[0]

        # Prepare updates
        updates = {}
        content_changed = False

        if title is not None:
            updates["title"] = title

        if description is not None:
            updates["description"] = description

        if category is not None:
            updates["category"] = category

        # Handle file update (reprocess content)
        if file is not None:
            content_changed = True

            # Validate file type
            if not file.filename:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Filename is required",
                )

            file_ext = Path(file.filename).suffix.lower()
            supported_extensions = [".pdf", ".docx", ".txt", ".md"]

            if file_ext not in supported_extensions:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported file type: {file_ext}. Supported types: {', '.join(supported_extensions)}",
                )

            # Save file temporarily
            temp_file = None
            try:
                with tempfile.NamedTemporaryFile(
                    delete=False, suffix=file_ext
                ) as temp_file:
                    content = await file.read()
                    temp_file.write(content)
                    temp_file_path = temp_file.name

                file_size = len(content)

                # Reprocess document with ContextDocumentProcessor
                processor = get_context_processor()

                metadata = {
                    "title": title or existing_doc["title"],
                    "description": description or existing_doc.get("description"),
                    "category": category or existing_doc["category"],
                    "filename": file.filename,
                    "file_type": file_ext,
                    "uploaded_by": current_user,
                    "updated_at": datetime.utcnow().isoformat(),
                }

                await processor.update_document(
                    document_id=document_id,
                    file_path=temp_file_path,
                    metadata=metadata,
                )

                # Update file-related fields
                updates["filename"] = file.filename
                updates["file_size"] = file_size
                updates["file_type"] = file_ext
                updates["version"] = existing_doc["version"] + 1

                logger.info(
                    "Document content reprocessed",
                    extra={
                        "document_id": document_id,
                        "new_filename": file.filename,
                        "file_size": file_size,
                    },
                )

            finally:
                # Clean up temporary file
                if temp_file and os.path.exists(temp_file_path):
                    try:
                        os.unlink(temp_file_path)
                    except Exception as e:
                        logger.warning(
                            f"Failed to delete temporary file: {e}",
                            extra={"temp_file": temp_file_path},
                        )

        # Update metadata in Supabase
        if updates:
            updates["updated_at"] = datetime.utcnow().isoformat()

            await supabase.execute_with_retry(
                lambda: supabase.client.table("context_documents")
                .update(updates)
                .eq("id", document_id)
                .execute()
            )

            logger.info(
                "Document metadata updated",
                extra={
                    "document_id": document_id,
                    "updated_fields": list(updates.keys()),
                    "content_changed": content_changed,
                },
            )

        # Fetch updated document
        result = await supabase.execute_with_retry(
            lambda: supabase.client.table("context_documents")
            .select("*")
            .eq("id", document_id)
            .execute()
        )

        updated_doc = result.data[0]

        return DocumentResponse(
            id=updated_doc["id"],
            title=updated_doc["title"],
            description=updated_doc.get("description"),
            category=updated_doc["category"],
            filename=updated_doc["filename"],
            file_size=updated_doc.get("file_size"),
            file_type=updated_doc.get("file_type"),
            uploaded_by=updated_doc.get("uploaded_by"),
            created_at=updated_doc["created_at"],
            updated_at=updated_doc["updated_at"],
            status=updated_doc["status"],
            version=updated_doc["version"],
        )

    except HTTPException:
        raise

    except Exception as e:
        logger.error(
            f"Failed to update document: {e}",
            extra={
                "document_id": document_id,
                "error_type": type(e).__name__,
                "error": str(e),
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update document: {str(e)}",
        )


# Lead intake endpoints
class LeadWebIntakeRequest(BaseModel):
    """Request model for web lead intake."""

    name: Optional[str] = Field(None, max_length=200)
    email: Optional[str] = Field(None, max_length=200)
    company: Optional[str] = Field(None, max_length=200)
    message: Optional[str] = Field(None, max_length=2000)


class LeadWebIntakeResponse(BaseModel):
    """Response model for web lead intake."""

    model_config = {"exclude_none": True}

    lead_id: str
    voice_offer_message: str
    room_token: Optional[str] = None
    room_url: Optional[str] = None


@app.post(
    "/api/leads/web",
    response_model=LeadWebIntakeResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Lead Intake"],
    responses={
        400: {"model": ErrorResponse, "description": "Bad Request"},
        500: {"model": ErrorResponse, "description": "Internal Server Error"},
    },
)
async def web_lead_intake(
    request: LeadWebIntakeRequest,
    accept_voice: bool = False,
):
    """
    Handle web lead intake and offer voice call.

    This endpoint:
    1. Accepts lead data from web form
    2. Creates an opportunity record in Supabase
    3. Returns a voice offer message
    4. If voice is accepted, creates LiveKit room and generates token

    Args:
        request: Lead data (name, email, company, message)
        accept_voice: Whether the lead accepts the voice call offer

    Returns:
        LeadWebIntakeResponse with lead_id, voice_offer_message, and optionally room_token/room_url

    Raises:
        HTTPException: If lead creation or room setup fails

    Validates:
        Requirements 1.1, 1.2, 1.3
    """
    from livekit_manager import get_livekit_manager
    from models import OpportunityData

    logger.info(
        "Web lead intake request received",
        extra={
            "name": request.name,
            "email": request.email,
            "company": request.company,
            "has_message": bool(request.message),
            "accept_voice": accept_voice,
        },
    )

    try:
        # Create opportunity record
        opportunity = OpportunityData(
            source="web",
            channel_metadata={
                "initial_contact_time": datetime.now(UTC).isoformat(),
                "user_agent": "web",
            },
            company_name=request.company,
            contact_name=request.name,
            contact_email=request.email,
            need_description=request.message,
        )

        # Save to Supabase
        await opportunity.save()

        logger.info(
            "Opportunity created from web lead",
            extra={
                "opportunity_id": str(opportunity.id),
                "company": request.company,
            },
        )

        # Requirement 1.1: Display text greeting offering voice call
        voice_offer_message = (
            "Thank you for your interest in Fail Fast! "
            "We'd love to learn more about your needs. "
            "Would you like to have a quick voice conversation with our AI assistant? "
            "It will only take a few minutes and help us understand how we can best help you."
        )

        response_data = {
            "lead_id": str(opportunity.id),
            "voice_offer_message": voice_offer_message,
        }

        # If voice is accepted, create LiveKit room and generate token
        if accept_voice:
            logger.info(
                "Voice call accepted, creating LiveKit room",
                extra={"opportunity_id": str(opportunity.id)},
            )

            # Requirement 1.2: Create LiveKit room
            livekit_manager = get_livekit_manager()
            room_name = await livekit_manager.create_room(
                opportunity_id=opportunity.id,
                channel="web",
            )

            # Requirement 1.3: Generate secure access token
            participant_identity = f"lead-{opportunity.id}"
            participant_name = request.name or "Guest"

            room_token = await livekit_manager.generate_token(
                room_name=room_name,
                participant_identity=participant_identity,
                participant_name=participant_name,
                metadata=str(opportunity.id),
            )

            # Construct room URL
            # In production, this should point to your frontend with the room token
            livekit_url = os.getenv("LIVEKIT_URL", "wss://your-livekit-server.com")
            room_url = f"{livekit_url}?token={room_token}"

            response_data["room_token"] = room_token
            response_data["room_url"] = room_url

            logger.info(
                "LiveKit room created and token generated",
                extra={
                    "opportunity_id": str(opportunity.id),
                    "room_name": room_name,
                },
            )

        return LeadWebIntakeResponse(**response_data)

    except ValueError as e:
        logger.error(
            f"Validation error during web lead intake: {e}",
            extra={"error": str(e)},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    except Exception as e:
        logger.error(
            f"Failed to process web lead intake: {e}",
            extra={
                "error_type": type(e).__name__,
                "error": str(e),
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process lead intake: {str(e)}",
        )


logger.info(
    "FastAPI application initialized",
    extra={
        "allowed_origins": ALLOWED_ORIGINS,
        "auth_enabled": bool(ADMIN_TOKEN),
    },
)
