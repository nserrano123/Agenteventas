"""
Unit tests for database client and data models.
"""

import os
from datetime import datetime
from uuid import UUID, uuid4

import pytest

# Mock environment variables for testing
os.environ["SUPABASE_URL"] = "https://test.supabase.co"
os.environ["SUPABASE_KEY"] = "test-key"

from database import SupabaseClient, get_supabase_client, init_supabase_client
from models import ConversationData, OpportunityData, calculate_qualification_score


class TestSupabaseClient:
    """Tests for SupabaseClient wrapper."""

    def test_client_initialization(self):
        """Test that client initializes with environment variables."""
        client = SupabaseClient()
        assert client.url == "https://test.supabase.co"
        assert client.key == "test-key"
        assert client.client is not None

    def test_client_initialization_with_params(self):
        """Test that client initializes with explicit parameters."""
        client = SupabaseClient(
            url="https://custom.supabase.co", key="custom-key"
        )
        assert client.url == "https://custom.supabase.co"
        assert client.key == "custom-key"

    def test_client_initialization_missing_credentials(self):
        """Test that client raises error when credentials are missing."""
        # Temporarily remove env vars
        url = os.environ.pop("SUPABASE_URL", None)
        key = os.environ.pop("SUPABASE_KEY", None)

        try:
            with pytest.raises(ValueError, match="Supabase URL and key must be provided"):
                SupabaseClient()
        finally:
            # Restore env vars
            if url:
                os.environ["SUPABASE_URL"] = url
            if key:
                os.environ["SUPABASE_KEY"] = key

    def test_service_client_not_available(self):
        """Test that service client raises error when key not provided."""
        # Temporarily remove service role key env var
        service_key = os.environ.pop("SUPABASE_SERVICE_ROLE_KEY", None)
        
        try:
            client = SupabaseClient()
            with pytest.raises(ValueError, match="Service role client not available"):
                _ = client.service_client
        finally:
            # Restore env var if it existed
            if service_key:
                os.environ["SUPABASE_SERVICE_ROLE_KEY"] = service_key

    def test_get_supabase_client_singleton(self):
        """Test that get_supabase_client returns singleton instance."""
        client1 = get_supabase_client()
        client2 = get_supabase_client()
        assert client1 is client2

    def test_init_supabase_client(self):
        """Test that init_supabase_client creates new instance."""
        client = init_supabase_client(
            url="https://new.supabase.co", key="new-key"
        )
        assert client.url == "https://new.supabase.co"
        assert client.key == "new-key"


class TestOpportunityData:
    """Tests for OpportunityData model."""

    def test_opportunity_creation_with_defaults(self):
        """Test creating opportunity with default values."""
        opp = OpportunityData(source="web")
        assert isinstance(opp.id, UUID)
        assert opp.source == "web"
        assert opp.qualification_score == 0
        assert opp.next_step == "pending"
        assert opp.company_name is None

    def test_opportunity_creation_with_values(self):
        """Test creating opportunity with specific values."""
        opp_id = uuid4()
        opp = OpportunityData(
            id=opp_id,
            source="whatsapp",
            company_name="Test Corp",
            country="Colombia",
            contact_name="Juan Pérez",
            primary_need="CRM",
            qualification_score=75,
        )
        assert opp.id == opp_id
        assert opp.source == "whatsapp"
        assert opp.company_name == "Test Corp"
        assert opp.country == "Colombia"
        assert opp.contact_name == "Juan Pérez"
        assert opp.primary_need == "CRM"
        assert opp.qualification_score == 75

    def test_opportunity_validation_valid(self):
        """Test validation passes for valid opportunity."""
        opp = OpportunityData(
            source="web",
            primary_need="ERP",
            urgency="high",
            qualification_score=50,
            next_step="demo",
            language_code="es",
        )
        errors = opp.validate()
        assert len(errors) == 0

    def test_opportunity_validation_invalid_source(self):
        """Test validation fails for invalid source."""
        opp = OpportunityData(source="invalid")
        errors = opp.validate()
        assert any("Invalid source" in error for error in errors)

    def test_opportunity_validation_invalid_primary_need(self):
        """Test validation fails for invalid primary_need."""
        opp = OpportunityData(source="web", primary_need="INVALID")
        errors = opp.validate()
        assert any("Invalid primary_need" in error for error in errors)

    def test_opportunity_validation_invalid_score(self):
        """Test validation fails for out-of-range qualification score."""
        opp = OpportunityData(source="web", qualification_score=150)
        errors = opp.validate()
        assert any("Qualification score must be between 0-100" in error for error in errors)

    def test_opportunity_validation_negative_users(self):
        """Test validation fails for negative user counts."""
        opp = OpportunityData(source="web", estimated_users_total=-5)
        errors = opp.validate()
        assert any("must be non-negative" in error for error in errors)

    def test_opportunity_to_dict(self):
        """Test converting opportunity to dictionary."""
        opp_id = uuid4()
        opp = OpportunityData(
            id=opp_id,
            source="web",
            company_name="Test Corp",
            qualification_score=75,
        )
        data = opp.to_dict()
        assert data["id"] == str(opp_id)
        assert data["source"] == "web"
        assert data["company_name"] == "Test Corp"
        assert data["qualification_score"] == 75

    def test_opportunity_from_dict(self):
        """Test creating opportunity from dictionary."""
        opp_id = uuid4()
        data = {
            "id": str(opp_id),
            "source": "whatsapp",
            "company_name": "Test Corp",
            "qualification_score": 80,
            "created_at": "2024-01-01T12:00:00Z",
        }
        opp = OpportunityData.from_dict(data)
        assert opp.id == opp_id
        assert opp.source == "whatsapp"
        assert opp.company_name == "Test Corp"
        assert opp.qualification_score == 80
        assert isinstance(opp.created_at, datetime)


class TestConversationData:
    """Tests for ConversationData model."""

    def test_conversation_creation_with_defaults(self):
        """Test creating conversation with default values."""
        conv = ConversationData(livekit_room_name="test-room")
        assert isinstance(conv.id, UUID)
        assert isinstance(conv.opportunity_id, UUID)
        assert conv.livekit_room_name == "test-room"
        assert conv.channel == "web"
        assert conv.language_code == "es"
        assert conv.transcript_text == ""

    def test_conversation_creation_with_values(self):
        """Test creating conversation with specific values."""
        conv_id = uuid4()
        opp_id = uuid4()
        conv = ConversationData(
            id=conv_id,
            opportunity_id=opp_id,
            livekit_room_name="test-room",
            channel="whatsapp",
            language_code="en",
            transcript_text="Hello world",
            duration_seconds=120,
        )
        assert conv.id == conv_id
        assert conv.opportunity_id == opp_id
        assert conv.channel == "whatsapp"
        assert conv.language_code == "en"
        assert conv.transcript_text == "Hello world"
        assert conv.duration_seconds == 120

    def test_conversation_validation_valid(self):
        """Test validation passes for valid conversation."""
        conv = ConversationData(
            livekit_room_name="test-room",
            channel="pstn",
            language_code="pt",
            duration_seconds=60,
        )
        errors = conv.validate()
        assert len(errors) == 0

    def test_conversation_validation_invalid_channel(self):
        """Test validation fails for invalid channel."""
        conv = ConversationData(
            livekit_room_name="test-room", channel="invalid"
        )
        errors = conv.validate()
        assert any("Invalid channel" in error for error in errors)

    def test_conversation_validation_invalid_language(self):
        """Test validation fails for invalid language_code."""
        conv = ConversationData(
            livekit_room_name="test-room", language_code="fr"
        )
        errors = conv.validate()
        assert any("Invalid language_code" in error for error in errors)

    def test_conversation_validation_negative_duration(self):
        """Test validation fails for negative duration."""
        conv = ConversationData(
            livekit_room_name="test-room", duration_seconds=-10
        )
        errors = conv.validate()
        assert any("Duration must be non-negative" in error for error in errors)

    def test_conversation_validation_empty_room_name(self):
        """Test validation fails for empty room name."""
        conv = ConversationData(livekit_room_name="")
        errors = conv.validate()
        assert any("livekit_room_name cannot be empty" in error for error in errors)

    def test_conversation_append_transcript_empty(self):
        """Test appending to empty transcript."""
        conv = ConversationData(livekit_room_name="test-room")
        conv.append_transcript("Hello")
        assert conv.transcript_text == "Hello"

    def test_conversation_append_transcript_existing(self):
        """Test appending to existing transcript."""
        conv = ConversationData(
            livekit_room_name="test-room", transcript_text="Hello"
        )
        conv.append_transcript("world")
        assert conv.transcript_text == "Hello world"

    def test_conversation_append_transcript_multiple(self):
        """Test multiple appends to transcript."""
        conv = ConversationData(livekit_room_name="test-room")
        conv.append_transcript("Hello")
        conv.append_transcript("beautiful")
        conv.append_transcript("world")
        assert conv.transcript_text == "Hello beautiful world"

    def test_conversation_to_dict(self):
        """Test converting conversation to dictionary."""
        conv_id = uuid4()
        opp_id = uuid4()
        conv = ConversationData(
            id=conv_id,
            opportunity_id=opp_id,
            livekit_room_name="test-room",
            channel="web",
            transcript_text="Test transcript",
        )
        data = conv.to_dict()
        assert data["id"] == str(conv_id)
        assert data["opportunity_id"] == str(opp_id)
        assert data["livekit_room_name"] == "test-room"
        assert data["channel"] == "web"
        assert data["transcript_text"] == "Test transcript"

    def test_conversation_from_dict(self):
        """Test creating conversation from dictionary."""
        conv_id = uuid4()
        opp_id = uuid4()
        data = {
            "id": str(conv_id),
            "opportunity_id": str(opp_id),
            "livekit_room_name": "test-room",
            "channel": "whatsapp",
            "language_code": "en",
            "transcript_text": "Test",
            "duration_seconds": 100,
            "created_at": "2024-01-01T12:00:00Z",
        }
        conv = ConversationData.from_dict(data)
        assert conv.id == conv_id
        assert conv.opportunity_id == opp_id
        assert conv.livekit_room_name == "test-room"
        assert conv.channel == "whatsapp"
        assert conv.language_code == "en"
        assert conv.transcript_text == "Test"
        assert conv.duration_seconds == 100
        assert isinstance(conv.created_at, datetime)


class TestQualificationScoring:
    """Tests for calculate_qualification_score function."""

    def test_score_starts_at_zero(self):
        """Test that score starts at 0 for empty opportunity (Requirement 17.1)."""
        opp = OpportunityData(source="web")
        score = calculate_qualification_score(opp)
        assert score == 0

    def test_score_company_name(self):
        """Test that company name adds 10 points (Requirement 17.2)."""
        opp = OpportunityData(source="web", company_name="Test Corp")
        score = calculate_qualification_score(opp)
        assert score == 10

    def test_score_company_name_empty_string(self):
        """Test that empty company name doesn't add points."""
        opp = OpportunityData(source="web", company_name="")
        score = calculate_qualification_score(opp)
        assert score == 0

    def test_score_company_name_whitespace(self):
        """Test that whitespace-only company name doesn't add points."""
        opp = OpportunityData(source="web", company_name="   ")
        score = calculate_qualification_score(opp)
        assert score == 0

    def test_score_pain_points(self):
        """Test that pain points add 20 points (Requirement 17.3)."""
        opp = OpportunityData(
            source="web",
            pain_points="Manual processes are slow and error-prone"
        )
        score = calculate_qualification_score(opp)
        assert score == 20

    def test_score_pain_points_empty(self):
        """Test that empty pain points don't add points."""
        opp = OpportunityData(source="web", pain_points="")
        score = calculate_qualification_score(opp)
        assert score == 0

    def test_score_current_software(self):
        """Test that current software adds 15 points (Requirement 17.4)."""
        opp = OpportunityData(source="web", current_software="Excel and email")
        score = calculate_qualification_score(opp)
        assert score == 15

    def test_score_current_software_empty(self):
        """Test that empty current software doesn't add points."""
        opp = OpportunityData(source="web", current_software="")
        score = calculate_qualification_score(opp)
        assert score == 0

    def test_score_user_count_above_threshold(self):
        """Test that user count > 10 adds 20 points (Requirement 17.5)."""
        opp = OpportunityData(source="web", estimated_users_total=15)
        score = calculate_qualification_score(opp)
        assert score == 20

    def test_score_user_count_at_threshold(self):
        """Test that user count = 10 doesn't add points."""
        opp = OpportunityData(source="web", estimated_users_total=10)
        score = calculate_qualification_score(opp)
        assert score == 0

    def test_score_user_count_below_threshold(self):
        """Test that user count < 10 doesn't add points."""
        opp = OpportunityData(source="web", estimated_users_total=5)
        score = calculate_qualification_score(opp)
        assert score == 0

    def test_score_user_count_from_specific_fields(self):
        """Test that user count is calculated from specific fields when total is None."""
        opp = OpportunityData(
            source="web",
            estimated_users_sales=5,
            estimated_users_hr=3,
            estimated_users_ops=4,
        )
        score = calculate_qualification_score(opp)
        # 5 + 3 + 4 = 12, which is > 10
        assert score == 20

    def test_score_user_count_from_specific_fields_below_threshold(self):
        """Test that calculated user count below threshold doesn't add points."""
        opp = OpportunityData(
            source="web",
            estimated_users_sales=3,
            estimated_users_hr=2,
            estimated_users_ops=4,
        )
        score = calculate_qualification_score(opp)
        # 3 + 2 + 4 = 9, which is <= 10
        assert score == 0

    def test_score_urgency_high(self):
        """Test that high urgency adds 15 points (Requirement 17.6)."""
        opp = OpportunityData(source="web", urgency="high")
        score = calculate_qualification_score(opp)
        assert score == 15

    def test_score_urgency_medium(self):
        """Test that medium urgency doesn't add points."""
        opp = OpportunityData(source="web", urgency="medium")
        score = calculate_qualification_score(opp)
        assert score == 0

    def test_score_urgency_low(self):
        """Test that low urgency doesn't add points."""
        opp = OpportunityData(source="web", urgency="low")
        score = calculate_qualification_score(opp)
        assert score == 0

    def test_score_next_step_demo(self):
        """Test that demo next step adds 20 points (Requirement 17.7)."""
        opp = OpportunityData(source="web", next_step="demo")
        score = calculate_qualification_score(opp)
        assert score == 20

    def test_score_next_step_meeting(self):
        """Test that meeting next step adds 20 points."""
        opp = OpportunityData(source="web", next_step="meeting")
        score = calculate_qualification_score(opp)
        assert score == 20

    def test_score_next_step_follow_up(self):
        """Test that follow_up next step adds 20 points."""
        opp = OpportunityData(source="web", next_step="follow_up")
        score = calculate_qualification_score(opp)
        assert score == 20

    def test_score_next_step_pending(self):
        """Test that pending next step doesn't add points."""
        opp = OpportunityData(source="web", next_step="pending")
        score = calculate_qualification_score(opp)
        assert score == 0

    def test_score_next_step_not_fit(self):
        """Test that not_fit next step doesn't add points."""
        opp = OpportunityData(source="web", next_step="not_fit")
        score = calculate_qualification_score(opp)
        assert score == 0

    def test_score_maximum_possible(self):
        """Test maximum possible score of 100 (Requirement 17.8)."""
        opp = OpportunityData(
            source="web",
            company_name="Test Corp",  # +10
            pain_points="Slow manual processes",  # +20
            current_software="Excel",  # +15
            estimated_users_total=50,  # +20
            urgency="high",  # +15
            next_step="demo",  # +20
        )
        score = calculate_qualification_score(opp)
        assert score == 100

    def test_score_partial_data(self):
        """Test scoring with partial data."""
        opp = OpportunityData(
            source="web",
            company_name="Test Corp",  # +10
            pain_points="Issues with current system",  # +20
            estimated_users_total=8,  # 0 (not > 10)
        )
        score = calculate_qualification_score(opp)
        assert score == 30

    def test_score_realistic_scenario_high_quality(self):
        """Test realistic high-quality lead scenario."""
        opp = OpportunityData(
            source="whatsapp",
            company_name="Acme Manufacturing",  # +10
            country="Colombia",
            contact_name="María García",
            primary_need="ERP",
            pain_points="Manual inventory tracking causing errors",  # +20
            current_software="QuickBooks",  # +15
            estimated_users_total=25,  # +20
            urgency="high",  # +15
            next_step="demo",  # +20
        )
        score = calculate_qualification_score(opp)
        assert score == 100

    def test_score_realistic_scenario_medium_quality(self):
        """Test realistic medium-quality lead scenario."""
        opp = OpportunityData(
            source="web",
            company_name="Small Business Inc",  # +10
            country="Mexico",
            primary_need="CRM",
            pain_points="Need better customer tracking",  # +20
            estimated_users_total=5,  # 0 (not > 10)
            urgency="medium",  # 0
            next_step="follow_up",  # +20
        )
        score = calculate_qualification_score(opp)
        assert score == 50

    def test_score_realistic_scenario_low_quality(self):
        """Test realistic low-quality lead scenario."""
        opp = OpportunityData(
            source="web",
            primary_need="OTHER",
            need_description="Just browsing",
            next_step="pending",
        )
        score = calculate_qualification_score(opp)
        assert score == 0
