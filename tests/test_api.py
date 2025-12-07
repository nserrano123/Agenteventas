"""
Unit tests for admin panel API endpoints.

Tests:
- Health check endpoint
- Authentication middleware
- Document upload endpoint
- Document list endpoint
- Document delete endpoint
- Document update endpoint
"""

import os
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import status
from fastapi.testclient import TestClient

# Set test environment variables before importing app
os.environ["ADMIN_API_TOKEN"] = "test-token"
os.environ["SUPABASE_URL"] = "https://test.supabase.co"
os.environ["SUPABASE_KEY"] = "test-key"
os.environ["OPENAI_API_KEY"] = "test-openai-key"

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from api import app

client = TestClient(app)


class TestHealthAndRoot:
    """Tests for health check and root endpoints."""

    def test_root_endpoint(self):
        """Test that root endpoint returns API information."""
        response = client.get("/")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "name" in data
        assert "version" in data
        assert data["name"] == "Sales Voice Agent Admin API"

    @patch("api.get_supabase_client")
    def test_health_check_healthy(self, mock_get_supabase):
        """Test health check when database is healthy."""
        mock_supabase = MagicMock()
        mock_supabase.health_check = AsyncMock(return_value=True)
        mock_get_supabase.return_value = mock_supabase

        response = client.get("/health")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["status"] == "healthy"
        assert data["database"] == "connected"

    @patch("api.get_supabase_client")
    def test_health_check_degraded(self, mock_get_supabase):
        """Test health check when database is unhealthy."""
        mock_supabase = MagicMock()
        mock_supabase.health_check = AsyncMock(return_value=False)
        mock_get_supabase.return_value = mock_supabase

        response = client.get("/health")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["status"] == "degraded"
        assert data["database"] == "disconnected"


class TestAuthentication:
    """Tests for authentication middleware."""

    def test_missing_auth_token(self):
        """Test that requests without auth token are rejected."""
        response = client.get("/api/admin/context/documents")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_invalid_auth_token(self):
        """Test that requests with invalid token are rejected."""
        response = client.get(
            "/api/admin/context/documents",
            headers={"Authorization": "Bearer invalid-token"},
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_valid_auth_token(self):
        """Test that requests with valid token are accepted."""
        with patch("api.get_supabase_client") as mock_get_supabase:
            mock_supabase = MagicMock()
            mock_result = MagicMock()
            mock_result.data = []
            mock_supabase.execute_with_retry = AsyncMock(return_value=mock_result)
            mock_supabase.client.table.return_value.select.return_value.eq.return_value.order.return_value = (
                MagicMock()
            )
            mock_get_supabase.return_value = mock_supabase

            response = client.get(
                "/api/admin/context/documents",
                headers={"Authorization": "Bearer test-token"},
            )
            assert response.status_code == status.HTTP_200_OK


class TestDocumentUpload:
    """Tests for document upload endpoint."""

    @patch("api.get_context_processor")
    @patch("api.get_supabase_client")
    def test_upload_pdf_document(self, mock_get_supabase, mock_get_processor):
        """Test uploading a PDF document."""
        # Mock processor
        mock_processor = MagicMock()
        doc_id = str(uuid4())
        mock_processor.process_document = AsyncMock(return_value=doc_id)
        mock_get_processor.return_value = mock_processor

        # Mock Supabase
        mock_supabase = MagicMock()
        mock_supabase.execute_with_retry = AsyncMock(return_value=MagicMock())
        mock_get_supabase.return_value = mock_supabase

        # Create test file
        file_content = b"PDF content"
        files = {"file": ("test.pdf", BytesIO(file_content), "application/pdf")}
        data = {
            "title": "Test Document",
            "description": "Test description",
            "category": "test",
        }

        response = client.post(
            "/api/admin/context/upload",
            files=files,
            data=data,
            headers={"Authorization": "Bearer test-token"},
        )

        assert response.status_code == status.HTTP_201_CREATED
        result = response.json()
        assert result["document_id"] == doc_id
        assert result["status"] == "processed"

    def test_upload_unsupported_file_type(self):
        """Test that unsupported file types are rejected."""
        files = {"file": ("test.exe", BytesIO(b"content"), "application/x-msdownload")}
        data = {"title": "Test"}

        response = client.post(
            "/api/admin/context/upload",
            files=files,
            data=data,
            headers={"Authorization": "Bearer test-token"},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Unsupported file type" in response.json()["detail"]

    def test_upload_without_file(self):
        """Test that upload without file is rejected."""
        data = {"title": "Test"}

        response = client.post(
            "/api/admin/context/upload",
            data=data,
            headers={"Authorization": "Bearer test-token"},
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestDocumentList:
    """Tests for document list endpoint."""

    @patch("api.get_supabase_client")
    def test_list_documents(self, mock_get_supabase):
        """Test listing all documents."""
        # Mock Supabase response
        mock_supabase = MagicMock()
        mock_result = MagicMock()
        mock_result.data = [
            {
                "id": str(uuid4()),
                "title": "Test Doc 1",
                "description": "Description 1",
                "category": "general",
                "filename": "test1.pdf",
                "file_size": 1024,
                "file_type": ".pdf",
                "uploaded_by": "admin",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "status": "active",
                "version": 1,
            }
        ]
        mock_supabase.execute_with_retry = AsyncMock(return_value=mock_result)
        mock_supabase.client.table.return_value.select.return_value.eq.return_value.order.return_value = (
            MagicMock()
        )
        mock_get_supabase.return_value = mock_supabase

        response = client.get(
            "/api/admin/context/documents",
            headers={"Authorization": "Bearer test-token"},
        )

        assert response.status_code == status.HTTP_200_OK
        documents = response.json()
        assert len(documents) == 1
        assert documents[0]["title"] == "Test Doc 1"

    @patch("api.get_supabase_client")
    def test_list_documents_with_category_filter(self, mock_get_supabase):
        """Test listing documents with category filter."""
        mock_supabase = MagicMock()
        mock_result = MagicMock()
        mock_result.data = []
        mock_supabase.execute_with_retry = AsyncMock(return_value=mock_result)
        mock_get_supabase.return_value = mock_supabase

        response = client.get(
            "/api/admin/context/documents?category=pricing",
            headers={"Authorization": "Bearer test-token"},
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == []


class TestDocumentDelete:
    """Tests for document delete endpoint."""

    @patch("api.get_context_processor")
    @patch("api.get_supabase_client")
    def test_delete_document(self, mock_get_supabase, mock_get_processor):
        """Test deleting a document."""
        doc_id = str(uuid4())

        # Mock Supabase
        mock_supabase = MagicMock()
        mock_result = MagicMock()
        mock_result.data = [{"id": doc_id, "title": "Test Doc"}]
        mock_supabase.execute_with_retry = AsyncMock(return_value=mock_result)
        mock_get_supabase.return_value = mock_supabase

        # Mock processor
        mock_processor = MagicMock()
        mock_processor.delete_document = AsyncMock(return_value=True)
        mock_get_processor.return_value = mock_processor

        response = client.delete(
            f"/api/admin/context/documents/{doc_id}",
            headers={"Authorization": "Bearer test-token"},
        )

        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert result["status"] == "deleted"
        assert result["document_id"] == doc_id

    @patch("api.get_supabase_client")
    def test_delete_nonexistent_document(self, mock_get_supabase):
        """Test deleting a document that doesn't exist."""
        doc_id = str(uuid4())

        # Mock Supabase to return empty result
        mock_supabase = MagicMock()
        mock_result = MagicMock()
        mock_result.data = []
        mock_supabase.execute_with_retry = AsyncMock(return_value=mock_result)
        mock_get_supabase.return_value = mock_supabase

        response = client.delete(
            f"/api/admin/context/documents/{doc_id}",
            headers={"Authorization": "Bearer test-token"},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_delete_invalid_document_id(self):
        """Test deleting with invalid document ID format."""
        response = client.delete(
            "/api/admin/context/documents/invalid-id",
            headers={"Authorization": "Bearer test-token"},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST


class TestDocumentUpdate:
    """Tests for document update endpoint."""

    @patch("api.get_supabase_client")
    def test_update_document_metadata(self, mock_get_supabase):
        """Test updating document metadata without file."""
        doc_id = str(uuid4())

        # Mock Supabase
        mock_supabase = MagicMock()

        # Mock for checking existence
        mock_check_result = MagicMock()
        mock_check_result.data = [
            {
                "id": doc_id,
                "title": "Old Title",
                "description": "Old description",
                "category": "general",
                "filename": "test.pdf",
                "file_size": 1024,
                "file_type": ".pdf",
                "uploaded_by": "admin",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "status": "active",
                "version": 1,
            }
        ]

        # Mock for fetching updated document
        mock_updated_result = MagicMock()
        mock_updated_result.data = [
            {
                "id": doc_id,
                "title": "New Title",
                "description": "Old description",
                "category": "general",
                "filename": "test.pdf",
                "file_size": 1024,
                "file_type": ".pdf",
                "uploaded_by": "admin",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-02T00:00:00Z",
                "status": "active",
                "version": 1,
            }
        ]

        mock_supabase.execute_with_retry = AsyncMock(
            side_effect=[mock_check_result, MagicMock(), mock_updated_result]
        )
        mock_get_supabase.return_value = mock_supabase

        data = {"title": "New Title"}

        response = client.put(
            f"/api/admin/context/documents/{doc_id}",
            data=data,
            headers={"Authorization": "Bearer test-token"},
        )

        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert result["title"] == "New Title"

    @patch("api.get_supabase_client")
    def test_update_nonexistent_document(self, mock_get_supabase):
        """Test updating a document that doesn't exist."""
        doc_id = str(uuid4())

        # Mock Supabase to return empty result
        mock_supabase = MagicMock()
        mock_result = MagicMock()
        mock_result.data = []
        mock_supabase.execute_with_retry = AsyncMock(return_value=mock_result)
        mock_get_supabase.return_value = mock_supabase

        data = {"title": "New Title"}

        response = client.put(
            f"/api/admin/context/documents/{doc_id}",
            data=data,
            headers={"Authorization": "Bearer test-token"},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestWebLeadIntake:
    """Tests for web lead intake endpoint."""

    @patch("models.OpportunityData")
    def test_web_greeting_message(self, mock_opportunity_class):
        """
        Test that endpoint returns expected greeting offering voice call.
        
        Validates: Requirements 1.1
        """
        # Mock OpportunityData
        mock_opportunity = MagicMock()
        mock_opportunity.id = uuid4()
        mock_opportunity.save = AsyncMock(return_value=mock_opportunity)
        mock_opportunity_class.return_value = mock_opportunity

        data = {
            "name": "Test User",
            "email": "test@example.com",
            "company": "Test Company",
            "message": "Interested in your services",
        }

        response = client.post(
            "/api/leads/web",
            json=data,
        )

        assert response.status_code == status.HTTP_201_CREATED
        result = response.json()
        
        # Verify greeting message is present
        assert "voice_offer_message" in result
        greeting = result["voice_offer_message"]
        
        # Verify greeting contains key elements per Requirement 1.1
        # Should offer a voice call
        assert "voice" in greeting.lower() or "conversation" in greeting.lower()
        
        # Should be welcoming/thanking
        assert "thank" in greeting.lower() or "welcome" in greeting.lower()
        
        # Should mention Fail Fast
        assert "fail fast" in greeting.lower()
        
        # Should be a question/offer (not a command)
        assert "?" in greeting or "would" in greeting.lower() or "like" in greeting.lower()

    @patch("models.OpportunityData")
    def test_web_lead_intake_without_voice(self, mock_opportunity_class):
        """Test web lead intake without accepting voice call."""
        # Mock OpportunityData
        mock_opportunity = MagicMock()
        mock_opportunity.id = uuid4()
        mock_opportunity.save = AsyncMock(return_value=mock_opportunity)
        mock_opportunity_class.return_value = mock_opportunity

        data = {
            "name": "John Doe",
            "email": "john@example.com",
            "company": "Test Corp",
            "message": "We need help with our sales process",
        }

        response = client.post(
            "/api/leads/web",
            json=data,
        )

        assert response.status_code == status.HTTP_201_CREATED
        result = response.json()
        assert "lead_id" in result
        assert "voice_offer_message" in result
        # When voice is not accepted, room_token and room_url should be None
        assert result.get("room_token") is None
        assert result.get("room_url") is None
        assert "voice conversation" in result["voice_offer_message"].lower()

    @patch("livekit_manager.get_livekit_manager")
    @patch("models.OpportunityData")
    def test_web_lead_intake_with_voice_accepted(
        self, mock_opportunity_class, mock_get_livekit
    ):
        """Test web lead intake with voice call accepted."""
        # Mock OpportunityData
        mock_opportunity = MagicMock()
        opportunity_id = uuid4()
        mock_opportunity.id = opportunity_id
        mock_opportunity.save = AsyncMock(return_value=mock_opportunity)
        mock_opportunity_class.return_value = mock_opportunity

        # Mock LiveKit manager
        mock_livekit = MagicMock()
        mock_livekit.create_room = AsyncMock(return_value=f"web-{opportunity_id}")
        mock_livekit.generate_token = AsyncMock(return_value="test-token-123")
        mock_get_livekit.return_value = mock_livekit

        data = {
            "name": "Jane Smith",
            "email": "jane@example.com",
            "company": "Another Corp",
            "message": "Interested in ERP solutions",
        }

        response = client.post(
            "/api/leads/web?accept_voice=true",
            json=data,
        )

        assert response.status_code == status.HTTP_201_CREATED
        result = response.json()
        assert "lead_id" in result
        assert "voice_offer_message" in result
        assert "room_token" in result
        assert "room_url" in result
        assert result["room_token"] == "test-token-123"
        assert "token=" in result["room_url"]

        # Verify LiveKit manager was called
        mock_livekit.create_room.assert_called_once()
        mock_livekit.generate_token.assert_called_once()

    @patch("models.OpportunityData")
    def test_web_lead_intake_minimal_data(self, mock_opportunity_class):
        """Test web lead intake with minimal data."""
        # Mock OpportunityData
        mock_opportunity = MagicMock()
        mock_opportunity.id = uuid4()
        mock_opportunity.save = AsyncMock(return_value=mock_opportunity)
        mock_opportunity_class.return_value = mock_opportunity

        data = {}  # Empty request

        response = client.post(
            "/api/leads/web",
            json=data,
        )

        assert response.status_code == status.HTTP_201_CREATED
        result = response.json()
        assert "lead_id" in result
        assert "voice_offer_message" in result

    @patch("models.OpportunityData")
    def test_web_lead_intake_save_failure(self, mock_opportunity_class):
        """Test web lead intake when opportunity save fails."""
        # Mock OpportunityData to raise exception on save
        mock_opportunity = MagicMock()
        mock_opportunity.save = AsyncMock(side_effect=Exception("Database error"))
        mock_opportunity_class.return_value = mock_opportunity

        data = {
            "name": "Test User",
            "email": "test@example.com",
        }

        response = client.post(
            "/api/leads/web",
            json=data,
        )

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert "Failed to process lead intake" in response.json()["detail"]
