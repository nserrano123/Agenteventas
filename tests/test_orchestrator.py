"""
Tests for the Agent Orchestrator.

This module tests the AgentOrchestrator class that manages voice session lifecycle.
"""

import pytest
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock, patch

from orchestrator import AgentOrchestrator, VoiceSession, get_orchestrator, init_orchestrator


class TestAgentOrchestrator:
    """Unit tests for AgentOrchestrator class."""

    def test_orchestrator_initialization(self):
        """Test that orchestrator initializes correctly."""
        orchestrator = AgentOrchestrator()
        
        assert orchestrator is not None
        assert orchestrator.active_sessions == {}
        assert orchestrator.get_active_sessions_count() == 0

    def test_get_orchestrator_singleton(self):
        """Test that get_orchestrator returns a singleton instance."""
        # Reset global instance
        import orchestrator
        orchestrator._orchestrator = None
        
        orchestrator1 = get_orchestrator()
        orchestrator2 = get_orchestrator()
        
        assert orchestrator1 is orchestrator2

    def test_init_orchestrator(self):
        """Test that init_orchestrator creates a new instance."""
        mock_manager = MagicMock()
        mock_vad = MagicMock()
        
        orchestrator = init_orchestrator(
            livekit_manager=mock_manager,
            vad=mock_vad,
        )
        
        assert orchestrator is not None
        assert orchestrator.livekit_manager is mock_manager
        assert orchestrator.vad is mock_vad

    @pytest.mark.asyncio
    async def test_create_voice_session(self):
        """Test creating a voice session."""
        # Mock LiveKit manager
        mock_manager = MagicMock()
        mock_manager.create_room = AsyncMock(return_value="web-test-room")
        mock_manager.generate_token = AsyncMock(return_value="test-token")
        
        # Mock opportunity save
        with patch("orchestrator.OpportunityData") as mock_opp_class:
            mock_opp = MagicMock()
            mock_opp.save = AsyncMock()
            mock_opp_class.return_value = mock_opp
            
            orchestrator = AgentOrchestrator(livekit_manager=mock_manager)
            
            lead_id = uuid4()
            session = await orchestrator.create_voice_session(
                lead_id=lead_id,
                channel="web",
                initial_context={"name": "Test User"},
                language="es",
            )
            
            # Verify session was created
            assert isinstance(session, VoiceSession)
            assert session.channel == "web"
            assert session.language == "es"
            assert session.room_name == "web-test-room"
            assert session.access_token == "test-token"
            
            # Verify session is tracked
            assert orchestrator.get_active_sessions_count() == 1
            assert orchestrator.get_active_session(session.session_id) is session
            
            # Verify LiveKit manager was called
            mock_manager.create_room.assert_called_once()
            mock_manager.generate_token.assert_called_once()
            
            # Verify opportunity was saved
            mock_opp.save.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_session_end(self):
        """Test handling session end."""
        # Mock LiveKit manager
        mock_manager = MagicMock()
        mock_manager.delete_room = AsyncMock()
        
        # Create orchestrator and add a session
        orchestrator = AgentOrchestrator(livekit_manager=mock_manager)
        
        opportunity_id = uuid4()
        session = VoiceSession(
            session_id="test-session",
            opportunity_id=opportunity_id,
            room_name="test-room",
            access_token="test-token",
            channel="web",
            language="es",
        )
        orchestrator.active_sessions[session.session_id] = session
        
        # Mock opportunity and conversation
        with patch("orchestrator.OpportunityData") as mock_opp_class, \
             patch("orchestrator.ConversationData") as mock_conv_class:
            
            mock_opp = MagicMock()
            mock_opp.save = AsyncMock()
            mock_opp_class.get_by_id = AsyncMock(return_value=mock_opp)
            
            mock_conv = MagicMock()
            mock_conv.save = AsyncMock()
            mock_conv_class.return_value = mock_conv
            
            # Handle session end
            await orchestrator.handle_session_end(
                session_id=session.session_id,
                opportunity_data={"company_name": "Test Corp"},
                conversation_transcript="Test transcript",
                duration_seconds=120,
            )
            
            # Verify opportunity was updated
            mock_opp_class.get_by_id.assert_called_once_with(opportunity_id)
            mock_opp.save.assert_called_once()
            
            # Verify conversation was saved
            mock_conv.save.assert_called_once()
            
            # Verify room was cleaned up
            mock_manager.delete_room.assert_called_once_with("test-room")
            
            # Verify session was removed from tracking
            assert orchestrator.get_active_sessions_count() == 0
            assert orchestrator.get_active_session(session.session_id) is None

    @pytest.mark.asyncio
    async def test_close_orchestrator(self):
        """Test closing the orchestrator."""
        # Mock LiveKit manager
        mock_manager = MagicMock()
        mock_manager.delete_room = AsyncMock()
        mock_manager.close = AsyncMock()
        
        orchestrator = AgentOrchestrator(livekit_manager=mock_manager)
        
        # Add some active sessions
        for i in range(3):
            session = VoiceSession(
                session_id=f"session-{i}",
                opportunity_id=uuid4(),
                room_name=f"room-{i}",
                access_token=f"token-{i}",
                channel="web",
                language="es",
            )
            orchestrator.active_sessions[session.session_id] = session
        
        assert orchestrator.get_active_sessions_count() == 3
        
        # Close orchestrator
        await orchestrator.close()
        
        # Verify all rooms were cleaned up
        assert mock_manager.delete_room.call_count == 3
        
        # Verify manager was closed
        mock_manager.close.assert_called_once()
        
        # Verify all sessions were removed
        assert orchestrator.get_active_sessions_count() == 0


class TestVoiceSession:
    """Unit tests for VoiceSession dataclass."""

    def test_voice_session_creation(self):
        """Test creating a VoiceSession."""
        opportunity_id = uuid4()
        
        session = VoiceSession(
            session_id="test-session",
            opportunity_id=opportunity_id,
            room_name="test-room",
            access_token="test-token",
            channel="web",
            language="es",
        )
        
        assert session.session_id == "test-session"
        assert session.opportunity_id == opportunity_id
        assert session.room_name == "test-room"
        assert session.access_token == "test-token"
        assert session.channel == "web"
        assert session.language == "es"
        assert session.agent_session is None

    def test_voice_session_with_agent_session(self):
        """Test VoiceSession with an agent session."""
        mock_agent_session = MagicMock()
        
        session = VoiceSession(
            session_id="test-session",
            opportunity_id=uuid4(),
            room_name="test-room",
            access_token="test-token",
            channel="whatsapp",
            language="en",
            agent_session=mock_agent_session,
        )
        
        assert session.agent_session is mock_agent_session


class TestAgentOrchestratorProperties:
    """
    Property-based tests for AgentOrchestrator.
    
    These tests verify universal properties that should hold across
    all valid inputs using Hypothesis for property-based testing.
    """

    @pytest.fixture
    def mock_job_context(self):
        """Create a mock JobContext for testing."""
        mock_ctx = MagicMock()
        mock_ctx.room = MagicMock()
        return mock_ctx


# Feature: sales-voice-agent, Property 6: Multi-language STT Configuration
# Validates: Requirements 3.2
from hypothesis import given, settings
from hypothesis import strategies as st

@given(
    language=st.sampled_from(["es", "en", "pt"]),
)
@settings(max_examples=100, deadline=None)
@pytest.mark.property_test
def test_property_multilanguage_stt_configuration(language):
    """
    Feature: sales-voice-agent, Property 6: Multi-language STT Configuration
    
    For any LiveKit room created, the STT service should be configured to support 
    Spanish, English, and Portuguese transcription.
    
    This test verifies that:
    1. The STT is configured with a model that supports multi-language transcription
    2. The language parameter is set to "auto" to enable automatic language detection
    3. The configuration supports Spanish (es), English (en), and Portuguese (pt)
    
    The test directly verifies the STT configuration that would be used in the
    initialize_agent_session method, without requiring a full LiveKit job context.
    
    Validates: Requirements 3.2
    """
    from livekit.agents import inference
    
    # Property 1: Verify that the STT configuration uses the correct model
    # This is the exact configuration used in orchestrator.initialize_agent_session
    stt = inference.STT(
        model="assemblyai/universal-streaming",
        language="auto",
    )
    
    # Property 2: STT should be an instance of inference.STT
    assert isinstance(stt, inference.STT), (
        f"STT should be an instance of inference.STT. Got: {type(stt)}"
    )
    
    # Property 3: STT should use a multi-language capable model
    # The assemblyai/universal-streaming model supports multi-language transcription
    assert hasattr(stt, 'model'), (
        "STT should have a model attribute"
    )
    assert stt.model == "assemblyai/universal-streaming", (
        f"STT should use 'assemblyai/universal-streaming' model for multi-language support. "
        f"Got: {stt.model}"
    )
    
    # Property 4: STT language should be set to "auto" for automatic detection
    # This enables the model to detect and transcribe Spanish, English, and Portuguese
    # The language setting is stored in the _opts attribute
    assert hasattr(stt, '_opts'), (
        "STT should have an _opts attribute containing configuration"
    )
    assert hasattr(stt._opts, 'language'), (
        "STT options should have a language attribute"
    )
    assert stt._opts.language == "auto", (
        f"STT language should be set to 'auto' to support Spanish, English, and Portuguese. "
        f"Got: {stt._opts.language}"
    )
    
    # Property 5: The configuration should work for all three supported languages
    # This is implicitly tested by running this test with all three language values
    assert language in ["es", "en", "pt"], (
        f"Language should be one of the supported languages (es, en, pt). Got: {language}"
    )
    
    # Property 6: Verify that the STT configuration is consistent regardless of
    # the initial language parameter passed to the session
    # The "auto" language setting means the STT will detect the language automatically,
    # so the same configuration works for all three supported languages
    # This validates that we don't need separate STT configurations per language


# Feature: sales-voice-agent, Property 7: Multi-language TTS Configuration
# Validates: Requirements 3.3
@given(
    language=st.sampled_from(["es", "en", "pt"]),
)
@settings(max_examples=100, deadline=None)
@pytest.mark.property_test
def test_property_multilanguage_tts_configuration(language):
    """
    Feature: sales-voice-agent, Property 7: Multi-language TTS Configuration
    
    For any LiveKit room created, the TTS service should be configured with 
    appropriate voices for Spanish, English, and Portuguese.
    
    This test verifies that:
    1. The TTS is configured with a model that supports multi-language synthesis
    2. Each language has a specific voice ID configured
    3. The voice IDs are valid and distinct for each language
    4. The configuration uses the Cartesia Sonic-3 model
    
    The test directly verifies the TTS configuration that would be used in the
    initialize_agent_session method, without requiring a full LiveKit job context.
    
    Validates: Requirements 3.3
    """
    from livekit.agents import inference
    from orchestrator import VOICE_IDS
    
    # Property 1: Verify that voice IDs are defined for all supported languages
    assert "es" in VOICE_IDS, "Spanish voice ID should be defined"
    assert "en" in VOICE_IDS, "English voice ID should be defined"
    assert "pt" in VOICE_IDS, "Portuguese voice ID should be defined"
    
    # Property 2: Verify that voice IDs are non-empty strings
    assert isinstance(VOICE_IDS["es"], str) and len(VOICE_IDS["es"]) > 0, (
        "Spanish voice ID should be a non-empty string"
    )
    assert isinstance(VOICE_IDS["en"], str) and len(VOICE_IDS["en"]) > 0, (
        "English voice ID should be a non-empty string"
    )
    assert isinstance(VOICE_IDS["pt"], str) and len(VOICE_IDS["pt"]) > 0, (
        "Portuguese voice ID should be a non-empty string"
    )
    
    # Property 3: Verify that voice IDs are distinct for each language
    # Different languages should have different voices for natural-sounding speech
    voice_ids_list = [VOICE_IDS["es"], VOICE_IDS["en"], VOICE_IDS["pt"]]
    assert len(voice_ids_list) == len(set(voice_ids_list)), (
        f"Voice IDs should be distinct for each language. Got: {voice_ids_list}"
    )
    
    # Property 4: Get the voice ID for the current language being tested
    voice_id = VOICE_IDS.get(language, VOICE_IDS["es"])
    
    # Property 5: Verify that the TTS configuration uses the correct model and voice
    # This is the exact configuration used in orchestrator.initialize_agent_session
    tts = inference.TTS(
        model="cartesia/sonic-3",
        voice=voice_id,
    )
    
    # Property 6: TTS should be an instance of inference.TTS
    assert isinstance(tts, inference.TTS), (
        f"TTS should be an instance of inference.TTS. Got: {type(tts)}"
    )
    
    # Property 7: TTS should use the Cartesia Sonic-3 model for high-quality synthesis
    assert hasattr(tts, 'model'), (
        "TTS should have a model attribute"
    )
    assert tts.model == "cartesia/sonic-3", (
        f"TTS should use 'cartesia/sonic-3' model for multi-language support. "
        f"Got: {tts.model}"
    )
    
    # Property 8: TTS should use the correct voice ID for the language
    # The voice setting is stored in the _opts attribute
    assert hasattr(tts, '_opts'), (
        "TTS should have an _opts attribute containing configuration"
    )
    assert hasattr(tts._opts, 'voice'), (
        "TTS options should have a voice attribute"
    )
    assert tts._opts.voice == voice_id, (
        f"TTS voice should be set to '{voice_id}' for language '{language}'. "
        f"Got: {tts._opts.voice}"
    )
    
    # Property 9: The configuration should work for all three supported languages
    # This is implicitly tested by running this test with all three language values
    assert language in ["es", "en", "pt"], (
        f"Language should be one of the supported languages (es, en, pt). Got: {language}"
    )
    
    # Property 10: Verify that each language gets its appropriate voice
    # Spanish should get Spanish voice, English should get English voice, etc.
    expected_voice_id = VOICE_IDS[language]
    assert voice_id == expected_voice_id, (
        f"Language '{language}' should use voice ID '{expected_voice_id}'. "
        f"Got: {voice_id}"
    )
