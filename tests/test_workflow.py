"""
Tests for the LangGraph workflow.
"""

import pytest
from uuid import uuid4

from workflow import (
    ConversationState,
    greeting_node,
    data_collection_node,
    classification_node,
    closing_node,
    route_to_discovery,
    create_sales_workflow,
)


def test_greeting_node_spanish():
    """Test greeting node with Spanish language."""
    state: ConversationState = {
        "opportunity_id": str(uuid4()),
        "language": "es",
        "channel": "web",
        "messages": [],
        "attempts": {},
        "classification_confidence": 0.0,
        "current_phase": "",
    }

    result = greeting_node(state)

    assert result["current_phase"] == "greeting"
    assert len(result["messages"]) == 1
    assert result["messages"][0]["role"] == "assistant"
    assert "Hola" in result["messages"][0]["content"]
    assert "Fail Fast" in result["messages"][0]["content"]


def test_greeting_node_english():
    """Test greeting node with English language."""
    state: ConversationState = {
        "opportunity_id": str(uuid4()),
        "language": "en",
        "channel": "web",
        "messages": [],
        "attempts": {},
        "classification_confidence": 0.0,
        "current_phase": "",
    }

    result = greeting_node(state)

    assert result["current_phase"] == "greeting"
    assert len(result["messages"]) == 1
    assert "Hello" in result["messages"][0]["content"]


def test_greeting_node_portuguese():
    """Test greeting node with Portuguese language."""
    state: ConversationState = {
        "opportunity_id": str(uuid4()),
        "language": "pt",
        "channel": "web",
        "messages": [],
        "attempts": {},
        "classification_confidence": 0.0,
        "current_phase": "",
    }

    result = greeting_node(state)

    assert result["current_phase"] == "greeting"
    assert len(result["messages"]) == 1
    assert "Olá" in result["messages"][0]["content"]


def test_data_collection_node_first_field():
    """Test data collection node requests first field."""
    state: ConversationState = {
        "opportunity_id": str(uuid4()),
        "language": "es",
        "channel": "web",
        "messages": [],
        "attempts": {},
        "classification_confidence": 0.0,
        "current_phase": "",
    }

    result = data_collection_node(state)

    assert result["current_phase"] == "data_collection"
    assert "attempts" in result
    assert result["attempts"]["company_name"] == 1
    assert len(result["messages"]) == 1
    assert "empresa" in result["messages"][0]["content"].lower()


def test_data_collection_node_with_existing_data():
    """Test data collection node skips fields that are already collected."""
    state: ConversationState = {
        "opportunity_id": str(uuid4()),
        "language": "es",
        "channel": "web",
        "company_name": "Test Corp",
        "country": "Colombia",
        "messages": [],
        "attempts": {"company_name": 1, "country": 1},
        "classification_confidence": 0.0,
        "current_phase": "",
    }

    result = data_collection_node(state)

    # Should ask for contact_name since company_name and country are filled
    assert result["attempts"]["contact_name"] == 1


def test_classification_node():
    """Test classification node classifies need domain."""
    state: ConversationState = {
        "opportunity_id": str(uuid4()),
        "language": "es",
        "channel": "web",
        "need_description": "Necesitamos un sistema para gestionar ventas y clientes",
        "messages": [],
        "attempts": {},
        "classification_confidence": 0.0,
        "current_phase": "",
    }

    result = classification_node(state)

    assert result["current_phase"] == "classification"
    assert result["primary_need"] == "CRM"
    assert result["classification_confidence"] == 1.0


def test_route_to_discovery_crm():
    """Test routing to CRM discovery node."""
    state: ConversationState = {
        "opportunity_id": str(uuid4()),
        "language": "es",
        "channel": "web",
        "primary_need": "CRM",
        "messages": [],
        "attempts": {},
        "classification_confidence": 1.0,
        "current_phase": "classification",
    }

    route = route_to_discovery(state)
    assert route == "discovery_crm"


def test_route_to_discovery_other():
    """Test routing for OTHER domain goes to closing."""
    state: ConversationState = {
        "opportunity_id": str(uuid4()),
        "language": "es",
        "channel": "web",
        "primary_need": "OTHER",
        "messages": [],
        "attempts": {},
        "classification_confidence": 1.0,
        "current_phase": "classification",
    }

    route = route_to_discovery(state)
    assert route == "closing"


def test_closing_node_summary():
    """Test closing node provides summary."""
    state: ConversationState = {
        "opportunity_id": str(uuid4()),
        "language": "es",
        "channel": "web",
        "company_name": "Test Corp",
        "country": "Colombia",
        "primary_need": "CRM",
        "pain_points": "No tenemos visibilidad del pipeline",
        "messages": [],
        "attempts": {},
        "classification_confidence": 1.0,
        "current_phase": "discovery_crm",
    }

    result = closing_node(state)

    assert result["current_phase"] == "closing"
    assert result["attempts"]["closing_step"] == 1
    assert len(result["messages"]) == 1
    assert "Test Corp" in result["messages"][0]["content"]


def test_workflow_creation():
    """Test that the workflow can be created and compiled."""
    workflow = create_sales_workflow()

    # Verify workflow was created
    assert workflow is not None

    # Verify we can get the graph structure
    graph = workflow.get_graph()
    assert graph is not None

    # Verify key nodes exist
    nodes = [node.id for node in graph.nodes.values()]
    assert "greeting" in nodes
    assert "data_collection" in nodes
    assert "classification" in nodes
    assert "discovery_crm" in nodes
    assert "closing" in nodes
    assert "complete" in nodes


@pytest.mark.asyncio
async def test_workflow_execution_basic():
    """Test basic workflow execution through greeting and data collection."""
    workflow = create_sales_workflow()

    initial_state: ConversationState = {
        "opportunity_id": str(uuid4()),
        "language": "es",
        "channel": "web",
        "messages": [],
        "attempts": {},
        "classification_confidence": 0.0,
        "current_phase": "",
    }

    # Execute workflow starting from greeting
    result = await workflow.ainvoke(initial_state)

    # Verify workflow executed
    assert result is not None
    assert "current_phase" in result
    assert len(result["messages"]) > 0


# Feature: sales-voice-agent, Property 12: Mandatory Data Collection Sequence
# Validates: Requirements 5.1, 5.2, 5.3, 5.4
@pytest.mark.property_test
def test_property_mandatory_data_collection_sequence():
    """
    Property 12: Mandatory Data Collection Sequence

    For any voice session, the system should request company name, location,
    contact information, and primary need in sequence.

    This property verifies that:
    1. The data collection node requests fields in the correct order
    2. Each field is requested before moving to the next
    3. The sequence is: company_name -> country -> contact_name -> primary_need
    4. The system tracks attempts for each field

    Validates: Requirements 5.1, 5.2, 5.3, 5.4
    """
    from hypothesis import given, settings
    from hypothesis import strategies as st

    # Define the expected sequence of fields (as they appear in attempts dict)
    expected_sequence = ["company_name", "country", "contact_name", "primary_need"]
    
    # Map field names to state keys
    field_to_state_key = {
        "company_name": "company_name",
        "country": "country",
        "contact_name": "contact_name",
        "primary_need": "need_description",
    }

    # Strategy for generating different language codes
    language_strategy = st.sampled_from(["es", "en", "pt"])
    channel_strategy = st.sampled_from(["web", "whatsapp", "pstn"])

    @given(language=language_strategy, channel=channel_strategy)
    @settings(max_examples=100, deadline=None)
    def run_property_test(language, channel):
        """Run the property test with generated language and channel."""
        # Create initial state with no collected data
        state: ConversationState = {
            "opportunity_id": str(uuid4()),
            "language": language,
            "channel": channel,
            "messages": [],
            "attempts": {},
            "classification_confidence": 0.0,
            "current_phase": "",
        }

        # Track which fields have been requested in order
        requested_fields = []
        previous_message_count = 0

        # Simulate the data collection process
        for iteration in range(len(expected_sequence)):
            # Store previous attempts state
            previous_attempts = dict(state.get("attempts", {}))
            
            # Call data_collection_node
            result = data_collection_node(state)

            # Verify the node is in data_collection phase
            assert result["current_phase"] in [
                "data_collection",
                "data_collection_complete",
            ], f"Expected data_collection phase, got {result['current_phase']}"

            # Check if a new message was added (field was requested)
            if len(result["messages"]) > previous_message_count:
                # Get the last message (the request)
                last_message = result["messages"][-1]
                assert (
                    last_message["role"] == "assistant"
                ), "Request message should be from assistant"

                # Find which field was just requested by comparing attempts
                newly_requested = None
                for field in expected_sequence:
                    current_count = result["attempts"].get(field, 0)
                    previous_count = previous_attempts.get(field, 0)
                    
                    # If this field's attempt count increased, it was just requested
                    if current_count > previous_count:
                        newly_requested = field
                        break

                assert newly_requested is not None, (
                    f"Could not determine which field was requested. "
                    f"Previous attempts: {previous_attempts}, "
                    f"Current attempts: {result['attempts']}"
                )

                requested_fields.append(newly_requested)

                # Verify the field is requested in the correct order
                expected_index = expected_sequence.index(newly_requested)
                actual_index = len(requested_fields) - 1

                assert actual_index == expected_index, (
                    f"Field '{newly_requested}' requested out of order. "
                    f"Expected position {expected_index}, got position {actual_index}. "
                    f"Sequence so far: {requested_fields}, Expected: {expected_sequence}"
                )

                # Verify the message content is appropriate for the language
                message_content = last_message["content"].lower()

                # Check for language-specific keywords in the request
                if language == "es":
                    # Spanish keywords
                    if newly_requested == "company_name":
                        assert "empresa" in message_content or "compañía" in message_content, \
                            f"Spanish company_name prompt should contain 'empresa' or 'compañía', got: {message_content}"
                    elif newly_requested == "country":
                        assert "país" in message_content or "ciudad" in message_content, \
                            f"Spanish country prompt should contain 'país' or 'ciudad', got: {message_content}"
                    elif newly_requested == "contact_name":
                        assert "nombre" in message_content or "rol" in message_content, \
                            f"Spanish contact_name prompt should contain 'nombre' or 'rol', got: {message_content}"
                    elif newly_requested == "primary_need":
                        assert "necesidad" in message_content or "dolor" in message_content, \
                            f"Spanish primary_need prompt should contain 'necesidad' or 'dolor', got: {message_content}"
                elif language == "en":
                    # English keywords
                    if newly_requested == "company_name":
                        assert "company" in message_content or "name" in message_content, \
                            f"English company_name prompt should contain 'company' or 'name', got: {message_content}"
                    elif newly_requested == "country":
                        assert "country" in message_content or "city" in message_content, \
                            f"English country prompt should contain 'country' or 'city', got: {message_content}"
                    elif newly_requested == "contact_name":
                        assert "name" in message_content or "role" in message_content, \
                            f"English contact_name prompt should contain 'name' or 'role', got: {message_content}"
                    elif newly_requested == "primary_need":
                        assert "need" in message_content or "pain" in message_content, \
                            f"English primary_need prompt should contain 'need' or 'pain', got: {message_content}"
                elif language == "pt":
                    # Portuguese keywords
                    if newly_requested == "company_name":
                        assert "empresa" in message_content or "nome" in message_content, \
                            f"Portuguese company_name prompt should contain 'empresa' or 'nome', got: {message_content}"
                    elif newly_requested == "country":
                        assert "país" in message_content or "cidade" in message_content, \
                            f"Portuguese country prompt should contain 'país' or 'cidade', got: {message_content}"
                    elif newly_requested == "contact_name":
                        assert "nome" in message_content or "função" in message_content, \
                            f"Portuguese contact_name prompt should contain 'nome' or 'função', got: {message_content}"
                    elif newly_requested == "primary_need":
                        assert "necessidade" in message_content or "dor" in message_content, \
                            f"Portuguese primary_need prompt should contain 'necessidade' or 'dor', got: {message_content}"

                previous_message_count = len(result["messages"])

            # Update state for next iteration
            state = result

            # If we've completed data collection, break
            if result["current_phase"] == "data_collection_complete":
                break

            # Simulate providing the data (to move to next field)
            if iteration < len(expected_sequence):
                expected_field = expected_sequence[iteration]
                state_key = field_to_state_key[expected_field]
                # Provide dummy data for this field
                state[state_key] = f"test_{expected_field}_value"

        # Verify all fields were requested in order
        assert len(requested_fields) == len(
            expected_sequence
        ), f"Not all fields were requested. Got: {requested_fields}, Expected: {expected_sequence}"

        for i, field in enumerate(requested_fields):
            assert (
                field == expected_sequence[i]
            ), f"Field at position {i} should be '{expected_sequence[i]}', got '{field}'"

    # Run the property test
    run_property_test()
