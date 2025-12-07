"""
Property-based tests for database schema validation.

These tests verify universal properties that should hold for all database operations.
"""

import logging
import os
import uuid
from typing import Any

import pytest
from hypothesis import given, settings, strategies as st
from supabase import Client, create_client

logger = logging.getLogger(__name__)

# Feature: sales-voice-agent, Property 25: Required Opportunity Fields
# Validates: Requirements 13.4


def get_supabase_client() -> Client:
    """Create a Supabase client for testing."""
    supabase_url = os.getenv("SUPABASE_URL")
    # Use service role key for testing to bypass RLS policies
    supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

    if not supabase_url or not supabase_key:
        pytest.skip("Supabase credentials not configured. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY environment variables.")

    client = create_client(supabase_url, supabase_key.strip())
    
    # Verify the opportunities table exists
    try:
        client.table("opportunities").select("*").limit(0).execute()
    except Exception as e:
        pytest.skip(
            f"Database schema not applied. Please run migrations first. "
            f"See migrations/QUICKSTART.md for instructions. Error: {e}"
        )
    
    return client


# Custom strategies for generating realistic test data
company_names = st.one_of(
    st.just("Acme Corp"),
    st.just("TechStart SAS"),
    st.just("Innovación Digital"),
    st.just("Empresa de Prueba"),
    st.text(
        min_size=3,
        max_size=50,
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd"), whitelist_characters=" "
        ),
    ),
)

contact_names = st.one_of(
    st.just("Juan Pérez"),
    st.just("Maria Silva"),
    st.just("John Smith"),
    st.text(
        min_size=3,
        max_size=50,
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll"), whitelist_characters=" "
        ),
    ),
)

contact_roles = st.sampled_from(
    ["CEO", "CTO", "CFO", "Operations Manager", "IT Director", "Sales Manager"]
)

countries = st.sampled_from(
    ["Colombia", "Mexico", "Brazil", "Argentina", "Chile", "Peru", "España"]
)

primary_needs = st.sampled_from(["ERP", "CRM", "TMS", "HEALTH", "HR", "OTHER"])

pain_points = st.one_of(
    st.just("No tenemos visibilidad del pipeline de ventas"),
    st.just("Our inventory management is chaotic"),
    st.just("Perdemos muito tempo com processos manuais"),
    st.text(min_size=10, max_size=200),
)

current_software = st.one_of(
    st.just("Excel"),
    st.just("SAP"),
    st.just("Salesforce"),
    st.just("Ninguno"),
    st.text(min_size=3, max_size=50),
)

next_steps = st.sampled_from(["demo", "meeting", "follow_up", "not_fit", "pending"])


# Feature: sales-voice-agent, Property 22: Opportunity Record Creation
# Validates: Requirements 13.1
@given(
    opportunity_data=st.fixed_dictionaries(
        {
            "source": st.sampled_from(["web", "whatsapp"]),
            "company_name": company_names,
            "contact_name": contact_names,
            "contact_role": contact_roles,
            "country": countries,
            "primary_need": primary_needs,
        }
    )
)
@settings(max_examples=100, deadline=None)
@pytest.mark.property_test
def test_property_opportunity_record_creation(opportunity_data: dict[str, Any]) -> None:
    """
    Property 22: Opportunity Record Creation

    For any completed mandatory data collection, the system should create
    an opportunity record in Supabase with a unique UUID.

    Validates: Requirements 13.1
    """
    supabase = get_supabase_client()

    # Generate a unique ID for this test opportunity
    opportunity_id = str(uuid.uuid4())

    try:
        # Insert the opportunity into the database
        insert_data = {
            "id": opportunity_id,
            **opportunity_data,
        }

        response = supabase.table("opportunities").insert(insert_data).execute()

        # Verify the insert was successful
        assert response.data is not None, "Insert response data should not be None"
        assert len(response.data) == 1, "Should insert exactly one record"

        inserted_record = response.data[0]

        # Verify the record has a unique UUID
        assert "id" in inserted_record, "Record should have an 'id' field"
        assert inserted_record["id"] == opportunity_id, "Record ID should match the inserted ID"

        # Verify the UUID is valid
        try:
            uuid.UUID(inserted_record["id"])
        except ValueError:
            pytest.fail(f"Record ID '{inserted_record['id']}' is not a valid UUID")

        # Retrieve the opportunity from the database to confirm persistence
        fetch_response = (
            supabase.table("opportunities").select("*").eq("id", opportunity_id).execute()
        )

        assert fetch_response.data is not None, "Fetch response data should not be None"
        assert len(fetch_response.data) == 1, "Should retrieve exactly one record"

        saved_opportunity = fetch_response.data[0]

        # Verify the saved record has the same UUID
        assert saved_opportunity["id"] == opportunity_id, "Saved record ID should match"

        # Verify mandatory data was persisted correctly
        for field in ["company_name", "contact_name", "contact_role", "country", "primary_need"]:
            assert (
                saved_opportunity[field] == opportunity_data[field]
            ), f"Field '{field}' value mismatch"

    finally:
        # Clean up: delete the test opportunity
        try:
            supabase.table("opportunities").delete().eq("id", opportunity_id).execute()
        except Exception as cleanup_error:
            # Log cleanup error but don't fail the test
            print(f"Warning: Failed to clean up test opportunity {opportunity_id}: {cleanup_error}")


# Feature: sales-voice-agent, Property 25: Required Opportunity Fields
# Validates: Requirements 13.4
@given(
    opportunity_data=st.fixed_dictionaries(
        {
            "source": st.sampled_from(["web", "whatsapp"]),
            "company_name": company_names,
            "contact_name": contact_names,
            "contact_role": contact_roles,
            "country": countries,
            "primary_need": primary_needs,
            "current_software": current_software,
            "pain_points": pain_points,
            "next_step": next_steps,
        }
    )
)
@settings(max_examples=100, deadline=None)
@pytest.mark.property_test
def test_property_required_opportunity_fields(opportunity_data: dict[str, Any]) -> None:
    """
    Property 25: Required Opportunity Fields

    For any saved opportunity record, it should contain values for:
    company_name, contact_name, contact_role, country, primary_need,
    current_software, pain_points, and next_step.

    Validates: Requirements 13.4
    """
    supabase = get_supabase_client()

    # Generate a unique ID for this test opportunity
    opportunity_id = str(uuid.uuid4())

    try:
        # Insert the opportunity into the database
        insert_data = {
            "id": opportunity_id,
            **opportunity_data,
        }

        response = supabase.table("opportunities").insert(insert_data).execute()

        # Verify the insert was successful
        assert response.data is not None
        assert len(response.data) == 1

        # Retrieve the opportunity from the database
        fetch_response = (
            supabase.table("opportunities").select("*").eq("id", opportunity_id).execute()
        )

        assert fetch_response.data is not None
        assert len(fetch_response.data) == 1

        saved_opportunity = fetch_response.data[0]

        # Verify all required fields are present and not None
        required_fields = [
            "company_name",
            "contact_name",
            "contact_role",
            "country",
            "primary_need",
            "current_software",
            "pain_points",
            "next_step",
        ]

        for field in required_fields:
            assert (
                field in saved_opportunity
            ), f"Required field '{field}' missing from saved opportunity"
            assert (
                saved_opportunity[field] is not None
            ), f"Required field '{field}' is None in saved opportunity"
            assert (
                saved_opportunity[field] != ""
            ), f"Required field '{field}' is empty string in saved opportunity"

        # Verify the values match what we inserted
        for field in required_fields:
            assert (
                saved_opportunity[field] == opportunity_data[field]
            ), f"Field '{field}' value mismatch: expected {opportunity_data[field]}, got {saved_opportunity[field]}"

    finally:
        # Clean up: delete the test opportunity
        try:
            supabase.table("opportunities").delete().eq("id", opportunity_id).execute()
        except Exception as cleanup_error:
            # Log cleanup error but don't fail the test
            print(f"Warning: Failed to clean up test opportunity {opportunity_id}: {cleanup_error}")


# Custom strategies for conversation data
livekit_room_names = st.one_of(
    st.just("web-room-12345"),
    st.just("whatsapp-room-67890"),
    st.just("pstn-room-abcde"),
    st.text(
        min_size=10,
        max_size=50,
        alphabet=st.characters(
            whitelist_categories=("Ll", "Nd"), whitelist_characters="-"
        ),
    ),
)

channels = st.sampled_from(["web", "whatsapp", "pstn"])

language_codes = st.sampled_from(["es", "en", "pt"])


# Feature: sales-voice-agent, Property 27: Conversation Record Creation
# Validates: Requirements 14.1
@given(
    conversation_data=st.fixed_dictionaries(
        {
            "livekit_room_name": livekit_room_names,
            "channel": channels,
            "language_code": language_codes,
        }
    )
)
@settings(max_examples=100, deadline=None)
@pytest.mark.property_test
def test_property_conversation_record_creation(conversation_data: dict[str, Any]) -> None:
    """
    Property 27: Conversation Record Creation

    For any voice session start, the system should create a conversation record
    in Supabase linked to the opportunity.

    Validates: Requirements 14.1
    """
    supabase = get_supabase_client()

    # Generate unique IDs for this test
    conversation_id = str(uuid.uuid4())
    opportunity_id = str(uuid.uuid4())

    try:
        # First, create a test opportunity to link to
        opportunity_data = {
            "id": opportunity_id,
            "source": "web",
            "company_name": "Test Company",
            "contact_name": "Test Contact",
            "contact_role": "CEO",
            "country": "Colombia",
            "primary_need": "CRM",
            "current_software": "Excel",
            "pain_points": "Need better sales tracking",
            "next_step": "demo",
        }

        supabase.table("opportunities").insert(opportunity_data).execute()

        # Insert the conversation into the database
        insert_data = {
            "id": conversation_id,
            "opportunity_id": opportunity_id,
            **conversation_data,
        }

        response = supabase.table("conversations").insert(insert_data).execute()

        # Verify the insert was successful
        assert response.data is not None, "Insert response data should not be None"
        assert len(response.data) == 1, "Should insert exactly one record"

        inserted_record = response.data[0]

        # Verify the record has a unique UUID
        assert "id" in inserted_record, "Record should have an 'id' field"
        assert inserted_record["id"] == conversation_id, "Record ID should match the inserted ID"

        # Verify the UUID is valid
        try:
            uuid.UUID(inserted_record["id"])
        except ValueError:
            pytest.fail(f"Record ID '{inserted_record['id']}' is not a valid UUID")

        # Verify the conversation is linked to the opportunity
        assert (
            "opportunity_id" in inserted_record
        ), "Record should have an 'opportunity_id' field"
        assert (
            inserted_record["opportunity_id"] == opportunity_id
        ), "Conversation should be linked to the correct opportunity"

        # Verify the opportunity_id is a valid UUID
        try:
            uuid.UUID(inserted_record["opportunity_id"])
        except ValueError:
            pytest.fail(
                f"Opportunity ID '{inserted_record['opportunity_id']}' is not a valid UUID"
            )

        # Retrieve the conversation from the database to confirm persistence
        fetch_response = (
            supabase.table("conversations").select("*").eq("id", conversation_id).execute()
        )

        assert fetch_response.data is not None, "Fetch response data should not be None"
        assert len(fetch_response.data) == 1, "Should retrieve exactly one record"

        saved_conversation = fetch_response.data[0]

        # Verify the saved record has the same UUID
        assert saved_conversation["id"] == conversation_id, "Saved record ID should match"

        # Verify the saved record is still linked to the opportunity
        assert (
            saved_conversation["opportunity_id"] == opportunity_id
        ), "Saved conversation should still be linked to the opportunity"

        # Verify conversation data was persisted correctly
        for field in ["livekit_room_name", "channel", "language_code"]:
            assert (
                saved_conversation[field] == conversation_data[field]
            ), f"Field '{field}' value mismatch"

        # Verify we can query conversations by opportunity_id
        opportunity_conversations = (
            supabase.table("conversations")
            .select("*")
            .eq("opportunity_id", opportunity_id)
            .execute()
        )

        assert (
            opportunity_conversations.data is not None
        ), "Should be able to query conversations by opportunity_id"
        assert (
            len(opportunity_conversations.data) >= 1
        ), "Should find at least one conversation for the opportunity"

        # Verify our conversation is in the results
        conversation_ids = [conv["id"] for conv in opportunity_conversations.data]
        assert (
            conversation_id in conversation_ids
        ), "Our conversation should be in the opportunity's conversations"

    finally:
        # Clean up: delete the test conversation and opportunity
        try:
            supabase.table("conversations").delete().eq("id", conversation_id).execute()
        except Exception as cleanup_error:
            print(
                f"Warning: Failed to clean up test conversation {conversation_id}: {cleanup_error}"
            )

        try:
            supabase.table("opportunities").delete().eq("id", opportunity_id).execute()
        except Exception as cleanup_error:
            print(
                f"Warning: Failed to clean up test opportunity {opportunity_id}: {cleanup_error}"
            )


# Feature: sales-voice-agent, Property 24: Qualification Score Calculation
# Validates: Requirements 13.3, 17.1-17.8
@given(
    opportunity_data=st.fixed_dictionaries(
        {
            "company_name": st.one_of(st.none(), st.just(""), st.text(min_size=1, max_size=50)),
            "pain_points": st.one_of(st.none(), st.just(""), st.text(min_size=1, max_size=200)),
            "current_software": st.one_of(st.none(), st.just(""), st.text(min_size=1, max_size=50)),
            "estimated_users_total": st.one_of(st.none(), st.integers(min_value=0, max_value=10000)),
            "estimated_users_sales": st.one_of(st.none(), st.integers(min_value=0, max_value=1000)),
            "estimated_users_hr": st.one_of(st.none(), st.integers(min_value=0, max_value=1000)),
            "estimated_users_ops": st.one_of(st.none(), st.integers(min_value=0, max_value=1000)),
            "urgency": st.one_of(st.none(), st.sampled_from(["low", "medium", "high"])),
            "next_step": st.sampled_from(["demo", "meeting", "follow_up", "not_fit", "pending"]),
        }
    )
)
@settings(max_examples=100, deadline=None)
@pytest.mark.property_test
def test_property_qualification_score_calculation(opportunity_data: dict[str, Any]) -> None:
    """
    Property 24: Qualification Score Calculation

    For any conversation end, the system should calculate a qualification score
    between 0-100 based on the collected opportunity data.

    Scoring algorithm (Requirements 17.1-17.8):
    - Company name provided: +10 points
    - Pain points clearly articulated: +20 points
    - Current software identified: +15 points
    - User count > 10: +20 points
    - High urgency: +15 points
    - Next step agreed upon (demo/meeting/follow_up): +20 points

    Validates: Requirements 13.3, 17.1-17.8
    """
    from models import OpportunityData, calculate_qualification_score
    from uuid import uuid4

    # Create an OpportunityData instance with the generated data
    opportunity = OpportunityData(
        id=uuid4(),
        source="web",
        company_name=opportunity_data["company_name"],
        pain_points=opportunity_data["pain_points"],
        current_software=opportunity_data["current_software"],
        estimated_users_total=opportunity_data["estimated_users_total"],
        estimated_users_sales=opportunity_data["estimated_users_sales"],
        estimated_users_hr=opportunity_data["estimated_users_hr"],
        estimated_users_ops=opportunity_data["estimated_users_ops"],
        urgency=opportunity_data["urgency"],
        next_step=opportunity_data["next_step"],
    )

    # Calculate the qualification score
    score = calculate_qualification_score(opportunity)

    # Property 1: Score must be in valid range [0, 100]
    assert 0 <= score <= 100, f"Score {score} is outside valid range [0, 100]"
    assert isinstance(score, int), f"Score {score} must be an integer"

    # Property 2: Score must be deterministic (same input = same output)
    score2 = calculate_qualification_score(opportunity)
    assert score == score2, "Score calculation must be deterministic"

    # Property 3: Verify scoring algorithm correctness
    expected_score = 0

    # Company name: +10 points if provided and non-empty
    if opportunity.company_name and opportunity.company_name.strip():
        expected_score += 10

    # Pain points: +20 points if provided and non-empty
    if opportunity.pain_points and opportunity.pain_points.strip():
        expected_score += 20

    # Current software: +15 points if provided and non-empty
    if opportunity.current_software and opportunity.current_software.strip():
        expected_score += 15

    # User count > 10: +20 points
    total_users = opportunity.estimated_users_total
    if total_users is None:
        # Calculate from specific user counts if available
        user_counts = [
            opportunity.estimated_users_sales or 0,
            opportunity.estimated_users_hr or 0,
            opportunity.estimated_users_ops or 0,
        ]
        if any(count > 0 for count in user_counts):
            total_users = sum(user_counts)

    if total_users is not None and total_users > 10:
        expected_score += 20

    # High urgency: +15 points
    if opportunity.urgency == "high":
        expected_score += 15

    # Next step agreed upon: +20 points (demo, meeting, follow_up)
    if opportunity.next_step in ["demo", "meeting", "follow_up"]:
        expected_score += 20

    assert score == expected_score, (
        f"Score {score} does not match expected {expected_score}. "
        f"Opportunity data: company_name={bool(opportunity.company_name and opportunity.company_name.strip())}, "
        f"pain_points={bool(opportunity.pain_points and opportunity.pain_points.strip())}, "
        f"current_software={bool(opportunity.current_software and opportunity.current_software.strip())}, "
        f"total_users={total_users}, urgency={opportunity.urgency}, next_step={opportunity.next_step}"
    )

    # Property 4: Score should never exceed maximum possible (100)
    assert score <= 100, f"Score {score} exceeds maximum possible score of 100"

    # Property 5: Score should be monotonic with respect to data completeness
    # More complete data should never result in a lower score
    # This is implicitly tested by the additive nature of the scoring algorithm


# Feature: sales-voice-agent, Property 2: Channel Metadata Persistence
# Validates: Requirements 1.4, 2.4
@given(
    channel=st.sampled_from(["web", "whatsapp"]),
    opportunity_data=st.fixed_dictionaries(
        {
            "company_name": company_names,
            "contact_name": contact_names,
            "contact_role": contact_roles,
            "country": countries,
            "primary_need": primary_needs,
        }
    ),
)
@settings(max_examples=100, deadline=None)
@pytest.mark.property_test
def test_property_channel_metadata_persistence(
    channel: str, opportunity_data: dict[str, Any]
) -> None:
    """
    Property 2: Channel Metadata Persistence

    For any voice session initiated from a specific channel (web or WhatsApp),
    the opportunity record should contain the correct channel value matching the source.

    This property ensures that when a voice session starts from a particular channel,
    the system correctly records and persists that channel information in the
    opportunity data, allowing proper tracking of lead sources.

    Validates: Requirements 1.4, 2.4
    """
    supabase = get_supabase_client()

    # Generate a unique ID for this test opportunity
    opportunity_id = str(uuid.uuid4())

    try:
        # Create an opportunity with the specified channel
        insert_data = {
            "id": opportunity_id,
            "source": channel,  # This is the channel from which the session was initiated
            **opportunity_data,
        }

        # Insert the opportunity into the database
        response = supabase.table("opportunities").insert(insert_data).execute()

        # Verify the insert was successful
        assert response.data is not None, "Insert response data should not be None"
        assert len(response.data) == 1, "Should insert exactly one record"

        inserted_record = response.data[0]

        # Property: The persisted channel should match the source channel
        assert (
            "source" in inserted_record
        ), "Record should have a 'source' field for channel tracking"
        assert (
            inserted_record["source"] == channel
        ), f"Channel mismatch: expected '{channel}', got '{inserted_record['source']}'"

        # Retrieve the opportunity from the database to confirm persistence
        fetch_response = (
            supabase.table("opportunities").select("*").eq("id", opportunity_id).execute()
        )

        assert fetch_response.data is not None, "Fetch response data should not be None"
        assert len(fetch_response.data) == 1, "Should retrieve exactly one record"

        saved_opportunity = fetch_response.data[0]

        # Property: The channel should persist correctly across database operations
        assert (
            saved_opportunity["source"] == channel
        ), f"Persisted channel mismatch: expected '{channel}', got '{saved_opportunity['source']}'"

        # Property: Channel value should be one of the valid options
        assert saved_opportunity["source"] in [
            "web",
            "whatsapp",
        ], f"Invalid channel value: {saved_opportunity['source']}"

        # Property: Channel metadata should be immutable once set
        # (i.e., the source channel should accurately reflect the original entry point)
        # This is verified by checking that the retrieved value matches what was inserted
        assert (
            saved_opportunity["source"] == insert_data["source"]
        ), "Channel should not change after persistence"

        # Additional verification: If channel is "web", it should match web intake
        if channel == "web":
            assert (
                saved_opportunity["source"] == "web"
            ), "Web channel should be recorded as 'web'"

        # Additional verification: If channel is "whatsapp", it should match WhatsApp intake
        if channel == "whatsapp":
            assert (
                saved_opportunity["source"] == "whatsapp"
            ), "WhatsApp channel should be recorded as 'whatsapp'"

        logger.info(
            "Channel metadata persistence verified",
            extra={
                "opportunity_id": opportunity_id,
                "channel": channel,
                "persisted_source": saved_opportunity["source"],
            },
        )

    finally:
        # Clean up: delete the test opportunity
        try:
            supabase.table("opportunities").delete().eq("id", opportunity_id).execute()
        except Exception as cleanup_error:
            # Log cleanup error but don't fail the test
            print(
                f"Warning: Failed to clean up test opportunity {opportunity_id}: {cleanup_error}"
            )
