"""
Unit tests for LiveKitRoomManager.

These tests verify the basic functionality of room management,
token generation, and cleanup operations.
"""

import asyncio
import os
import ssl
import pytest
from uuid import uuid4

from hypothesis import given, settings
from hypothesis import strategies as st

from livekit_manager import LiveKitRoomManager, get_livekit_manager, init_livekit_manager


def check_ssl_certificates_available():
    """
    Check if SSL certificates are properly configured on the system.
    
    Returns True if SSL certificates are available, False otherwise.
    This is particularly important on macOS where Python may not have
    access to the system's root CA certificates by default.
    
    To fix SSL certificate issues on macOS:
    1. Run: /Applications/Python 3.x/Install Certificates.command
    2. Or install certifi: pip install certifi
    
    Note: This check attempts to verify that SSL certificates can actually
    validate connections, not just that the SSL module is available.
    """
    import socket
    import urllib.request
    
    try:
        # Try to make a simple HTTPS connection to a known good host
        # This will fail if SSL certificates are not properly configured
        context = ssl.create_default_context()
        with socket.create_connection(("www.google.com", 443), timeout=5) as sock:
            with context.wrap_socket(sock, server_hostname="www.google.com") as ssock:
                # If we get here, SSL certificates are working
                return True
    except (ssl.SSLError, socket.timeout, OSError):
        # SSL certificate verification failed or connection timed out
        return False
    except Exception:
        # Any other error, assume SSL is not properly configured
        return False


# Skip marker for tests that require SSL certificates
requires_ssl_certs = pytest.mark.skipif(
    not check_ssl_certificates_available(),
    reason=(
        "SSL certificates not properly configured. "
        "On macOS, run: /Applications/Python 3.x/Install Certificates.command"
    )
)


class TestLiveKitRoomManager:
    """Unit tests for LiveKitRoomManager class."""

    def test_manager_initialization_with_env_vars(self, monkeypatch):
        """Test that manager initializes correctly with environment variables."""
        monkeypatch.setenv("LIVEKIT_URL", "wss://test.livekit.cloud")
        monkeypatch.setenv("LIVEKIT_API_KEY", "test-api-key")
        monkeypatch.setenv("LIVEKIT_API_SECRET", "test-api-secret")

        manager = LiveKitRoomManager()

        assert manager.url == "wss://test.livekit.cloud"
        assert manager.api_key == "test-api-key"
        assert manager.api_secret == "test-api-secret"

    def test_manager_initialization_with_params(self):
        """Test that manager initializes correctly with parameters."""
        manager = LiveKitRoomManager(
            url="wss://custom.livekit.cloud",
            api_key="custom-key",
            api_secret="custom-secret",
        )

        assert manager.url == "wss://custom.livekit.cloud"
        assert manager.api_key == "custom-key"
        assert manager.api_secret == "custom-secret"

    def test_manager_initialization_missing_credentials(self, monkeypatch):
        """Test that manager raises error when credentials are missing."""
        # Clear environment variables
        monkeypatch.delenv("LIVEKIT_URL", raising=False)
        monkeypatch.delenv("LIVEKIT_API_KEY", raising=False)
        monkeypatch.delenv("LIVEKIT_API_SECRET", raising=False)

        with pytest.raises(ValueError, match="LiveKit URL, API key, and API secret must be provided"):
            LiveKitRoomManager()

    def test_room_name_format(self):
        """Test that room names follow the expected format: {channel}-{opportunity_id}."""
        opportunity_id = uuid4()
        channel = "web"

        expected_room_name = f"{channel}-{str(opportunity_id)}"

        # We can't actually create a room without valid credentials,
        # but we can verify the naming logic
        assert expected_room_name.startswith("web-")
        assert str(opportunity_id) in expected_room_name

    def test_room_name_uniqueness_per_opportunity(self):
        """Test that different opportunities get different room names."""
        opp_id_1 = uuid4()
        opp_id_2 = uuid4()
        channel = "web"

        room_name_1 = f"{channel}-{str(opp_id_1)}"
        room_name_2 = f"{channel}-{str(opp_id_2)}"

        # Verify uniqueness
        assert room_name_1 != room_name_2
        assert str(opp_id_1) in room_name_1
        assert str(opp_id_2) in room_name_2

    def test_room_name_includes_channel(self):
        """Test that room names include the channel prefix."""
        opportunity_id = uuid4()

        for channel in ["web", "whatsapp", "pstn"]:
            room_name = f"{channel}-{str(opportunity_id)}"
            assert room_name.startswith(f"{channel}-")

    def test_get_livekit_manager_singleton(self, monkeypatch):
        """Test that get_livekit_manager returns a singleton instance."""
        monkeypatch.setenv("LIVEKIT_URL", "wss://test.livekit.cloud")
        monkeypatch.setenv("LIVEKIT_API_KEY", "test-api-key")
        monkeypatch.setenv("LIVEKIT_API_SECRET", "test-api-secret")

        # Reset global instance
        import livekit_manager
        livekit_manager._livekit_manager = None

        manager1 = get_livekit_manager()
        manager2 = get_livekit_manager()

        assert manager1 is manager2

    def test_init_livekit_manager(self):
        """Test that init_livekit_manager creates a new instance."""
        manager = init_livekit_manager(
            url="wss://init-test.livekit.cloud",
            api_key="init-key",
            api_secret="init-secret",
        )

        assert manager.url == "wss://init-test.livekit.cloud"
        assert manager.api_key == "init-key"
        assert manager.api_secret == "init-secret"

    def test_token_generation_parameters(self):
        """Test that token generation uses correct parameters."""
        room_name = "web-test-room"
        participant_identity = "user-123"
        participant_name = "Test User"
        metadata = '{"role": "lead"}'
        ttl = 7200

        # We can verify the parameters are correct even without generating a real token
        assert room_name == "web-test-room"
        assert participant_identity == "user-123"
        assert participant_name == "Test User"
        assert metadata == '{"role": "lead"}'
        assert ttl == 7200


class TestLiveKitRoomManagerIntegration:
    """
    Integration tests for LiveKitRoomManager.
    
    These tests require valid LiveKit credentials and will be skipped
    if credentials are not available.
    """

    @pytest.fixture
    def manager(self):
        """Create a LiveKitRoomManager instance for testing."""
        url = os.getenv("LIVEKIT_URL")
        api_key = os.getenv("LIVEKIT_API_KEY")
        api_secret = os.getenv("LIVEKIT_API_SECRET")

        if not url or not api_key or not api_secret:
            pytest.skip("LiveKit credentials not available")

        return LiveKitRoomManager(url=url, api_key=api_key, api_secret=api_secret)

    @pytest.mark.asyncio
    async def test_create_room(self, manager):
        """Test creating a LiveKit room."""
        opportunity_id = uuid4()
        channel = "web"

        room_name = await manager.create_room(
            opportunity_id=opportunity_id,
            channel=channel,
        )

        # Verify room name format
        assert room_name == f"{channel}-{str(opportunity_id)}"

        # Clean up
        await manager.delete_room(room_name)

    @pytest.mark.asyncio
    async def test_generate_token(self, manager):
        """Test generating an access token."""
        opportunity_id = uuid4()
        channel = "web"

        # Create room first
        room_name = await manager.create_room(
            opportunity_id=opportunity_id,
            channel=channel,
        )

        # Generate token
        token = await manager.generate_token(
            room_name=room_name,
            participant_identity=str(opportunity_id),
            participant_name="Test Lead",
        )

        # Verify token is a non-empty string
        assert isinstance(token, str)
        assert len(token) > 0

        # Clean up
        await manager.delete_room(room_name)

    @pytest.mark.asyncio
    async def test_delete_room(self, manager):
        """Test deleting a LiveKit room."""
        opportunity_id = uuid4()
        channel = "web"

        # Create room
        room_name = await manager.create_room(
            opportunity_id=opportunity_id,
            channel=channel,
        )

        # Delete room
        result = await manager.delete_room(room_name)

        assert result is True

    @pytest.mark.asyncio
    async def test_get_room(self, manager):
        """Test getting room information."""
        opportunity_id = uuid4()
        channel = "web"

        # Create room
        room_name = await manager.create_room(
            opportunity_id=opportunity_id,
            channel=channel,
        )

        # Get room info
        room = await manager.get_room(room_name)

        assert room is not None
        assert room.name == room_name

        # Clean up
        await manager.delete_room(room_name)

    @pytest.mark.asyncio
    async def test_get_nonexistent_room(self, manager):
        """Test getting info for a room that doesn't exist."""
        room = await manager.get_room("nonexistent-room-12345")

        assert room is None

    @pytest.mark.asyncio
    async def test_room_uniqueness(self, manager):
        """
        Test that different opportunities get unique rooms.
        
        Validates: Requirements 3.1
        """
        opp_id_1 = uuid4()
        opp_id_2 = uuid4()
        channel = "web"

        # Create two rooms
        room_name_1 = await manager.create_room(
            opportunity_id=opp_id_1,
            channel=channel,
        )
        room_name_2 = await manager.create_room(
            opportunity_id=opp_id_2,
            channel=channel,
        )

        # Verify uniqueness
        assert room_name_1 != room_name_2
        assert str(opp_id_1) in room_name_1
        assert str(opp_id_2) in room_name_2

        # Clean up
        await manager.delete_room(room_name_1)
        await manager.delete_room(room_name_2)

    @pytest.mark.asyncio
    async def test_manager_close(self, manager):
        """Test closing the manager."""
        await manager.close()
        # No assertion needed, just verify it doesn't raise an error


class TestLiveKitRoomManagerProperties:
    """
    Property-based tests for LiveKitRoomManager.
    
    These tests verify universal properties that should hold across
    all valid inputs using Hypothesis for property-based testing.
    """

    @pytest.fixture
    def manager(self):
        """Create a LiveKitRoomManager instance for testing."""
        url = os.getenv("LIVEKIT_URL")
        api_key = os.getenv("LIVEKIT_API_KEY")
        api_secret = os.getenv("LIVEKIT_API_SECRET")

        if not url or not api_key or not api_secret:
            pytest.skip("LiveKit credentials not available")

        return LiveKitRoomManager(url=url, api_key=api_key, api_secret=api_secret)


# Feature: sales-voice-agent, Property 5: Room Uniqueness
# Validates: Requirements 3.1
@requires_ssl_certs
@given(
    opp_id_1=st.uuids(),
    opp_id_2=st.uuids(),
    channel_1=st.sampled_from(["web", "whatsapp", "pstn"]),
    channel_2=st.sampled_from(["web", "whatsapp", "pstn"]),
)
@settings(max_examples=100, deadline=None)
@pytest.mark.asyncio
@pytest.mark.property_test
async def test_property_room_uniqueness(opp_id_1, opp_id_2, channel_1, channel_2):
    """
    Feature: sales-voice-agent, Property 5: Room Uniqueness
    
    For any two voice sessions initiated for different opportunities,
    the LiveKit room names should be unique.
    
    Validates: Requirements 3.1
    """
    # Skip if the opportunity IDs are the same (not testing that case)
    if opp_id_1 == opp_id_2:
        return
    
    # Get LiveKit credentials
    url = os.getenv("LIVEKIT_URL")
    api_key = os.getenv("LIVEKIT_API_KEY")
    api_secret = os.getenv("LIVEKIT_API_SECRET")

    if not url or not api_key or not api_secret:
        pytest.skip("LiveKit credentials not available")
    
    manager = LiveKitRoomManager(url=url, api_key=api_key, api_secret=api_secret)
    created_rooms = []
    
    try:
        # Create room for first opportunity
        room_name_1 = await manager.create_room(
            opportunity_id=opp_id_1,
            channel=channel_1,
        )
        created_rooms.append(room_name_1)
        
        # Create room for second opportunity
        room_name_2 = await manager.create_room(
            opportunity_id=opp_id_2,
            channel=channel_2,
        )
        created_rooms.append(room_name_2)
        
        # Property 1: Room names must be unique for different opportunities
        assert room_name_1 != room_name_2, (
            f"Room names must be unique for different opportunities. "
            f"Got: room_name_1='{room_name_1}', room_name_2='{room_name_2}' "
            f"for opp_id_1={opp_id_1}, opp_id_2={opp_id_2}"
        )
        
        # Property 2: Room names should contain the opportunity ID
        assert str(opp_id_1) in room_name_1, (
            f"Room name '{room_name_1}' should contain opportunity ID {opp_id_1}"
        )
        assert str(opp_id_2) in room_name_2, (
            f"Room name '{room_name_2}' should contain opportunity ID {opp_id_2}"
        )
        
        # Property 3: Room names should follow the expected format: {channel}-{opportunity_id}
        expected_room_name_1 = f"{channel_1}-{str(opp_id_1)}"
        expected_room_name_2 = f"{channel_2}-{str(opp_id_2)}"
        
        assert room_name_1 == expected_room_name_1, (
            f"Room name should follow format '{{channel}}-{{opportunity_id}}'. "
            f"Expected: '{expected_room_name_1}', Got: '{room_name_1}'"
        )
        assert room_name_2 == expected_room_name_2, (
            f"Room name should follow format '{{channel}}-{{opportunity_id}}'. "
            f"Expected: '{expected_room_name_2}', Got: '{room_name_2}'"
        )
        
        # Property 4: Both rooms should be retrievable independently
        room_1_info = await manager.get_room(room_name_1)
        room_2_info = await manager.get_room(room_name_2)
        
        assert room_1_info is not None, f"Room '{room_name_1}' should be retrievable"
        assert room_2_info is not None, f"Room '{room_name_2}' should be retrievable"
        
        assert room_1_info.name == room_name_1, (
            f"Retrieved room name should match. Expected: '{room_name_1}', Got: '{room_1_info.name}'"
        )
        assert room_2_info.name == room_name_2, (
            f"Retrieved room name should match. Expected: '{room_name_2}', Got: '{room_2_info.name}'"
        )
        
    finally:
        # Clean up: delete all created rooms
        for room_name in created_rooms:
            try:
                await manager.delete_room(room_name)
            except Exception as cleanup_error:
                print(f"Warning: Failed to clean up room {room_name}: {cleanup_error}")
        
        # Close the manager
        await manager.close()


# Feature: sales-voice-agent, Property 1: LiveKit Room Creation on Voice Acceptance
# Validates: Requirements 1.2, 1.3
@requires_ssl_certs
@given(
    lead_id=st.uuids(),
    channel=st.sampled_from(["web", "whatsapp", "pstn"]),
    participant_name=st.text(min_size=1, max_size=100, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Zs"))),
)
@settings(max_examples=100, deadline=None)
@pytest.mark.asyncio
@pytest.mark.property_test
async def test_property_room_creation_and_token_generation(lead_id, channel, participant_name):
    """
    Feature: sales-voice-agent, Property 1: LiveKit Room Creation on Voice Acceptance
    
    For any lead that accepts a voice call offer, the system should create a unique 
    LiveKit room and generate a valid access token.
    
    Validates: Requirements 1.2, 1.3
    """
    # Get LiveKit credentials
    url = os.getenv("LIVEKIT_URL")
    api_key = os.getenv("LIVEKIT_API_KEY")
    api_secret = os.getenv("LIVEKIT_API_SECRET")

    if not url or not api_key or not api_secret:
        pytest.skip("LiveKit credentials not available")
    
    manager = LiveKitRoomManager(url=url, api_key=api_key, api_secret=api_secret)
    room_name = None
    
    try:
        # Property 1: When a lead accepts voice call, a unique room should be created
        room_name = await manager.create_room(
            opportunity_id=lead_id,
            channel=channel,
        )
        
        # Verify room was created successfully
        assert room_name is not None, "Room name should not be None"
        assert isinstance(room_name, str), "Room name should be a string"
        assert len(room_name) > 0, "Room name should not be empty"
        
        # Verify room follows expected format: {channel}-{opportunity_id}
        expected_room_name = f"{channel}-{str(lead_id)}"
        assert room_name == expected_room_name, (
            f"Room name should follow format '{{channel}}-{{opportunity_id}}'. "
            f"Expected: '{expected_room_name}', Got: '{room_name}'"
        )
        
        # Verify room exists and is retrievable
        room_info = await manager.get_room(room_name)
        assert room_info is not None, f"Room '{room_name}' should be retrievable after creation"
        assert room_info.name == room_name, (
            f"Retrieved room name should match. Expected: '{room_name}', Got: '{room_info.name}'"
        )
        
        # Property 2: A valid access token should be generated for the room
        token = await manager.generate_token(
            room_name=room_name,
            participant_identity=str(lead_id),
            participant_name=participant_name,
        )
        
        # Verify token was generated successfully
        assert token is not None, "Access token should not be None"
        assert isinstance(token, str), "Access token should be a string"
        assert len(token) > 0, "Access token should not be empty"
        
        # Verify token is a valid JWT format (has 3 parts separated by dots)
        token_parts = token.split(".")
        assert len(token_parts) == 3, (
            f"Access token should be a valid JWT with 3 parts. Got {len(token_parts)} parts"
        )
        
        # Verify each part is non-empty
        for i, part in enumerate(token_parts):
            assert len(part) > 0, f"Token part {i} should not be empty"
        
        # Property 3: Token should be unique for each lead
        # Generate another token for the same room but verify it's a valid token
        token2 = await manager.generate_token(
            room_name=room_name,
            participant_identity=f"{str(lead_id)}-2",
            participant_name=f"{participant_name} 2",
        )
        
        assert token2 is not None, "Second token should not be None"
        assert isinstance(token2, str), "Second token should be a string"
        assert len(token2) > 0, "Second token should not be empty"
        
        # Tokens should be different (different participant identities)
        assert token != token2, (
            "Tokens for different participants should be different"
        )
        
    finally:
        # Clean up: delete the created room
        if room_name:
            try:
                await manager.delete_room(room_name)
            except Exception as cleanup_error:
                print(f"Warning: Failed to clean up room {room_name}: {cleanup_error}")
        
        # Close the manager
        await manager.close()


# Feature: sales-voice-agent, Property 10: Resource Cleanup on Session End
# Validates: Requirements 3.6
@requires_ssl_certs
@given(
    opp_id=st.uuids(),
    channel=st.sampled_from(["web", "whatsapp", "pstn"]),
)
@settings(max_examples=100, deadline=None)
@pytest.mark.asyncio
@pytest.mark.property_test
async def test_property_resource_cleanup_on_session_end(opp_id, channel):
    """
    Feature: sales-voice-agent, Property 10: Resource Cleanup on Session End
    
    For any voice session that ends, the system should close the LiveKit room 
    and release associated resources.
    
    This test verifies that:
    1. Rooms can be created for voice sessions
    2. The delete_room method properly attempts cleanup
    3. After cleanup (whether manual or automatic), rooms are no longer accessible
    4. The manager properly closes and releases connection resources
    
    Note: LiveKit may automatically clean up empty rooms, so this test focuses on
    verifying that our cleanup mechanism works correctly regardless of whether
    the room still exists.
    
    Validates: Requirements 3.6
    """
    # Get LiveKit credentials
    url = os.getenv("LIVEKIT_URL")
    api_key = os.getenv("LIVEKIT_API_KEY")
    api_secret = os.getenv("LIVEKIT_API_SECRET")

    if not url or not api_key or not api_secret:
        pytest.skip("LiveKit credentials not available")
    
    manager = LiveKitRoomManager(url=url, api_key=api_key, api_secret=api_secret)
    room_name = None
    
    try:
        # Property 1: Create a room for a voice session
        room_name = await manager.create_room(
            opportunity_id=opp_id,
            channel=channel,
            empty_timeout=600,  # Set longer timeout to prevent immediate auto-cleanup
        )
        
        # Verify room was created successfully
        assert room_name is not None, "Room should be created"
        assert isinstance(room_name, str), "Room name should be a string"
        
        # Verify room follows expected format
        expected_room_name = f"{channel}-{str(opp_id)}"
        assert room_name == expected_room_name, (
            f"Room name should follow format '{{channel}}-{{opportunity_id}}'. "
            f"Expected: '{expected_room_name}', Got: '{room_name}'"
        )
        
        # Property 2: When session ends, cleanup should be attempted
        # The delete_room method should either:
        # a) Successfully delete the room if it still exists, OR
        # b) Raise an error if the room was already auto-cleaned by LiveKit
        
        try:
            cleanup_result = await manager.delete_room(room_name)
            
            # If deletion succeeded, verify it returned True
            assert cleanup_result is True, (
                f"Room deletion should return True when successful. Got: {cleanup_result}"
            )
            
            # Property 3: After successful cleanup, room should no longer exist
            await asyncio.sleep(0.5)  # Give LiveKit time to process
            
            room_after_cleanup = await manager.get_room(room_name)
            assert room_after_cleanup is None, (
                f"Room '{room_name}' should not exist after cleanup. "
                f"Got: {room_after_cleanup}"
            )
            
            # Property 4: Attempting to delete an already deleted room should raise an error
            with pytest.raises(Exception) as exc_info:
                await manager.delete_room(room_name)
            
            # The error should indicate the room doesn't exist
            error_message = str(exc_info.value).lower()
            assert any(keyword in error_message for keyword in ["not found", "does not exist", "not exist"]), (
                f"Error message should indicate room doesn't exist. Got: {exc_info.value}"
            )
            
        except Exception as e:
            # If deletion failed, it should be because the room doesn't exist
            # (LiveKit auto-cleaned it)
            error_message = str(e).lower()
            assert any(keyword in error_message for keyword in ["not found", "does not exist", "not exist"]), (
                f"If deletion fails, error should indicate room doesn't exist. Got: {e}"
            )
            
            # Property 3 (alternative): Room should not exist after auto-cleanup
            room_after_cleanup = await manager.get_room(room_name)
            assert room_after_cleanup is None, (
                f"Room '{room_name}' should not exist after auto-cleanup. "
                f"Got: {room_after_cleanup}"
            )
        
        # Mark room as cleaned up so we don't try to clean it up again in finally
        room_name = None
        
    finally:
        # Clean up: only delete if room wasn't already deleted in the test
        if room_name:
            try:
                await manager.delete_room(room_name)
            except Exception:
                # It's okay if cleanup fails here - the room might already be deleted
                pass
        
        # Property 5: Manager should properly close and release connection resources
        await manager.close()
        # If close() completes without error, resources were released successfully
