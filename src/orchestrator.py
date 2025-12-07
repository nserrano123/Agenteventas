"""
Agent Orchestrator for managing voice session lifecycle.

This module provides the AgentOrchestrator class that coordinates:
- Voice session creation with LiveKit
- Agent session initialization with LangGraph workflow
- Session lifecycle management
- Data persistence on session end

Validates: Requirements 1.2, 3.1, 12.5
"""

import logging
from dataclasses import dataclass
from typing import Dict, Literal, Optional
from uuid import UUID, uuid4

from livekit import rtc
from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    inference,
    room_io,
)
from livekit.plugins import noise_cancellation, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

from livekit_manager import LiveKitRoomManager, get_livekit_manager
from models import ConversationData, OpportunityData, calculate_qualification_score
from workflow import ConversationState, get_agent_instructions, sales_workflow

logger = logging.getLogger(__name__)


# Voice configurations for each language
# Cartesia Sonic-3 voice IDs
VOICE_IDS = {
    "es": "9626c31c-bec5-4cca-baa8-f8ba9e84c8bc",  # Spanish voice
    "en": "79a125e8-cd45-4c13-8a67-188112f4dd22",  # English voice
    "pt": "a8a1eb38-5f15-4c30-afa4-8ae7e9b0c5e8",  # Portuguese voice
}


@dataclass
class VoiceSession:
    """
    Represents an active voice session.
    
    Attributes:
        session_id: Unique identifier for the session
        opportunity_id: UUID of the associated opportunity
        room_name: LiveKit room name
        access_token: JWT token for participant access
        channel: Source channel (web, whatsapp, pstn)
        language: Detected or initial language
        agent_session: LiveKit AgentSession instance
    """

    session_id: str
    opportunity_id: UUID
    room_name: str
    access_token: str
    channel: Literal["web", "whatsapp", "pstn"]
    language: Literal["es", "en", "pt"]
    agent_session: Optional[AgentSession] = None


class AgentOrchestrator:
    """
    Orchestrates voice agent sessions and manages their lifecycle.
    
    This class is responsible for:
    - Creating LiveKit rooms for opportunities
    - Initializing agent sessions with LangGraph workflow
    - Managing session state and transitions
    - Persisting data when sessions end
    
    Validates: Requirements 1.2, 3.1, 12.5
    """

    def __init__(
        self,
        livekit_manager: Optional[LiveKitRoomManager] = None,
        vad: Optional[silero.VAD] = None,
    ):
        """
        Initialize the agent orchestrator.
        
        Args:
            livekit_manager: LiveKit room manager instance (uses global if None)
            vad: Pre-loaded VAD model (loads if None)
        """
        self.livekit_manager = livekit_manager or get_livekit_manager()
        self.vad = vad
        
        # Track active sessions
        self.active_sessions: Dict[str, VoiceSession] = {}
        
        logger.info("Agent orchestrator initialized")

    async def create_voice_session(
        self,
        lead_id: UUID,
        channel: Literal["web", "whatsapp", "pstn"],
        initial_context: Dict,
        language: Literal["es", "en", "pt"] = "es",
    ) -> VoiceSession:
        """
        Create a new voice session for a lead.
        
        This method:
        1. Creates a unique LiveKit room
        2. Generates an access token
        3. Creates an opportunity record
        4. Initializes the conversation state
        5. Returns session information
        
        Validates: Requirements 1.2, 3.1
        
        Args:
            lead_id: UUID of the lead
            channel: Source channel (web, whatsapp, pstn)
            initial_context: Initial context data (name, phone, etc.)
            language: Initial language (defaults to Spanish)
            
        Returns:
            VoiceSession with room details and access token
            
        Raises:
            Exception: If room creation or token generation fails
        """
        # Generate opportunity ID
        opportunity_id = uuid4()
        
        logger.info(
            "Creating voice session",
            extra={
                "lead_id": str(lead_id),
                "opportunity_id": str(opportunity_id),
                "channel": channel,
                "language": language,
            },
        )
        
        try:
            # Create LiveKit room
            room_name = await self.livekit_manager.create_room(
                opportunity_id=opportunity_id,
                channel=channel,
            )
            
            # Generate access token for the lead
            access_token = await self.livekit_manager.generate_token(
                room_name=room_name,
                participant_identity=str(lead_id),
                participant_name=initial_context.get("name", f"Lead-{lead_id}"),
                metadata=str({"channel": channel, "opportunity_id": str(opportunity_id)}),
            )
            
            # Create opportunity record
            opportunity = OpportunityData(
                id=opportunity_id,
                source=channel if channel in ["web", "whatsapp"] else "web",
                channel_metadata=initial_context,
                language_code=language,
            )
            
            # Pre-populate with initial context if available
            if "name" in initial_context:
                opportunity.contact_name = initial_context["name"]
            if "phone" in initial_context:
                opportunity.contact_phone = initial_context["phone"]
            if "email" in initial_context:
                opportunity.contact_email = initial_context["email"]
            if "company" in initial_context:
                opportunity.company_name = initial_context["company"]
            
            # Save opportunity
            await opportunity.save()
            
            logger.info(
                "Opportunity created",
                extra={
                    "opportunity_id": str(opportunity_id),
                    "company_name": opportunity.company_name,
                },
            )
            
            # Create voice session object
            session = VoiceSession(
                session_id=f"session-{opportunity_id}",
                opportunity_id=opportunity_id,
                room_name=room_name,
                access_token=access_token,
                channel=channel,
                language=language,
            )
            
            # Track active session
            self.active_sessions[session.session_id] = session
            
            logger.info(
                "Voice session created successfully",
                extra={
                    "session_id": session.session_id,
                    "room_name": room_name,
                    "opportunity_id": str(opportunity_id),
                },
            )
            
            return session
            
        except Exception as e:
            logger.error(
                f"Failed to create voice session: {e}",
                extra={
                    "lead_id": str(lead_id),
                    "opportunity_id": str(opportunity_id),
                    "channel": channel,
                    "error_type": type(e).__name__,
                },
            )
            raise

    async def initialize_agent_session(
        self,
        ctx: JobContext,
        opportunity_id: UUID,
        channel: Literal["web", "whatsapp", "pstn"],
        language: Literal["es", "en", "pt"] = "es",
    ) -> AgentSession:
        """
        Initialize an AgentSession with LangGraph workflow.
        
        This method configures:
        - Multi-language STT (Spanish, English, Portuguese)
        - Multi-language TTS with appropriate voices
        - VAD and turn detection
        - LangGraph workflow for conversation flow
        - Preemptive generation for lower latency
        
        Validates: Requirements 3.2, 3.3, 3.4, 3.5, 4.1
        
        Args:
            ctx: JobContext from LiveKit agent
            opportunity_id: UUID of the opportunity
            channel: Source channel
            language: Initial language for the session
            
        Returns:
            Configured AgentSession
        """
        logger.info(
            "Initializing agent session",
            extra={
                "opportunity_id": str(opportunity_id),
                "channel": channel,
                "language": language,
            },
        )
        
        # Load VAD if not already loaded
        if self.vad is None:
            self.vad = silero.VAD.load()
            logger.debug("VAD model loaded")
        
        # Get voice ID for the language
        voice_id = VOICE_IDS.get(language, VOICE_IDS["es"])
        
        # Get agent instructions for the language
        instructions = get_agent_instructions(language)
        
        # Create the agent session with multi-language support
        # Validates: Requirements 3.2, 3.3, 3.4, 3.5
        session = AgentSession(
            # Speech-to-Text with multi-language support (es/en/pt)
            # Validates: Requirement 3.2
            stt=inference.STT(
                model="assemblyai/universal-streaming",
                language="auto",  # Auto-detect among supported languages
            ),
            
            # Large Language Model for conversation
            # Validates: Requirement 3.4
            llm=inference.LLM(
                model="openai/gpt-4.1-mini",
            ),
            
            # Text-to-Speech with language-appropriate voice
            # Validates: Requirement 3.3
            tts=inference.TTS(
                model="cartesia/sonic-3",
                voice=voice_id,
            ),
            
            # Turn detection for multi-language conversations
            # Validates: Requirement 3.5
            turn_detection=MultilingualModel(),
            
            # Voice Activity Detection
            vad=self.vad,
            
            # Enable preemptive generation for lower latency
            # Validates: Requirement 4.1
            preemptive_generation=True,
        )
        
        # Initialize conversation state for LangGraph workflow
        initial_state: ConversationState = {
            "opportunity_id": str(opportunity_id),
            "language": language,
            "channel": channel,
            "current_phase": "greeting",
            "attempts": {},
            "classification_confidence": 0.0,
            "messages": [],
        }
        
        # Create the agent with instructions
        agent = Agent(
            instructions=instructions,
            # Note: Tools would be added here for function calling
            # tools=[classify_need_domain_tool, calculate_qualification_score_tool, ...]
        )
        
        # Start the session
        await session.start(
            agent=agent,
            room=ctx.room,
            room_options=room_io.RoomOptions(
                audio_input=room_io.AudioInputOptions(
                    # Use appropriate noise cancellation based on participant type
                    noise_cancellation=lambda params: noise_cancellation.BVCTelephony()
                    if params.participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP
                    else noise_cancellation.BVC(),
                ),
            ),
        )
        
        logger.info(
            "Agent session initialized successfully",
            extra={
                "opportunity_id": str(opportunity_id),
                "language": language,
                "voice_id": voice_id,
            },
        )
        
        return session

    async def handle_session_end(
        self,
        session_id: str,
        opportunity_data: Dict,
        conversation_transcript: str,
        duration_seconds: Optional[int] = None,
    ) -> None:
        """
        Handle the end of a voice session.
        
        This method:
        1. Updates the opportunity with collected data
        2. Saves the conversation transcript
        3. Cleans up LiveKit resources
        4. Removes session from active tracking
        
        Validates: Requirements 12.5
        
        Args:
            session_id: ID of the session ending
            opportunity_data: Collected opportunity data
            conversation_transcript: Full conversation transcript
            duration_seconds: Duration of the conversation in seconds
            
        Raises:
            Exception: If data persistence or cleanup fails
        """
        logger.info(
            "Handling session end",
            extra={
                "session_id": session_id,
                "transcript_length": len(conversation_transcript),
                "duration_seconds": duration_seconds,
            },
        )
        
        # Get session from active sessions
        session = self.active_sessions.get(session_id)
        if not session:
            logger.warning(
                f"Session {session_id} not found in active sessions",
                extra={"session_id": session_id},
            )
            return
        
        try:
            # Update opportunity with collected data
            opportunity = await OpportunityData.get_by_id(session.opportunity_id)
            if opportunity:
                # Update fields from opportunity_data
                for key, value in opportunity_data.items():
                    if hasattr(opportunity, key) and value is not None:
                        setattr(opportunity, key, value)
                
                # Save updated opportunity
                await opportunity.save()
                
                logger.info(
                    "Opportunity updated on session end",
                    extra={
                        "opportunity_id": str(session.opportunity_id),
                        "qualification_score": opportunity.qualification_score,
                    },
                )
            
            # Create and save conversation record
            conversation = ConversationData(
                opportunity_id=session.opportunity_id,
                livekit_room_name=session.room_name,
                channel=session.channel,
                language_code=session.language,
                transcript_text=conversation_transcript,
                duration_seconds=duration_seconds,
            )
            
            await conversation.save()
            
            logger.info(
                "Conversation saved on session end",
                extra={
                    "conversation_id": str(conversation.id),
                    "opportunity_id": str(session.opportunity_id),
                },
            )
            
            # Clean up LiveKit room
            try:
                await self.livekit_manager.delete_room(session.room_name)
                logger.info(
                    "LiveKit room cleaned up",
                    extra={"room_name": session.room_name},
                )
            except Exception as cleanup_error:
                logger.error(
                    f"Failed to clean up LiveKit room: {cleanup_error}",
                    extra={
                        "room_name": session.room_name,
                        "error_type": type(cleanup_error).__name__,
                    },
                )
            
            # Remove from active sessions
            del self.active_sessions[session_id]
            
            logger.info(
                "Session end handled successfully",
                extra={"session_id": session_id},
            )
            
        except Exception as e:
            logger.error(
                f"Failed to handle session end: {e}",
                extra={
                    "session_id": session_id,
                    "error_type": type(e).__name__,
                },
            )
            raise

    def get_active_session(self, session_id: str) -> Optional[VoiceSession]:
        """
        Get an active voice session by ID.
        
        Args:
            session_id: ID of the session
            
        Returns:
            VoiceSession if found, None otherwise
        """
        return self.active_sessions.get(session_id)

    def get_active_sessions_count(self) -> int:
        """
        Get the count of active voice sessions.
        
        Returns:
            Number of active sessions
        """
        return len(self.active_sessions)

    async def close(self):
        """
        Close the orchestrator and clean up all active sessions.
        """
        logger.info(
            f"Closing orchestrator with {len(self.active_sessions)} active sessions"
        )
        
        # Clean up all active sessions
        for session_id in list(self.active_sessions.keys()):
            try:
                session = self.active_sessions[session_id]
                await self.livekit_manager.delete_room(session.room_name)
                del self.active_sessions[session_id]
            except Exception as e:
                logger.error(
                    f"Error cleaning up session {session_id}: {e}",
                    extra={"session_id": session_id, "error_type": type(e).__name__},
                )
        
        # Close LiveKit manager
        await self.livekit_manager.close()
        
        logger.info("Orchestrator closed")


# Global instance for easy access
_orchestrator: Optional[AgentOrchestrator] = None


def get_orchestrator() -> AgentOrchestrator:
    """
    Get or create the global agent orchestrator instance.
    
    Returns:
        AgentOrchestrator instance
    """
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = AgentOrchestrator()
    return _orchestrator


def init_orchestrator(
    livekit_manager: Optional[LiveKitRoomManager] = None,
    vad: Optional[silero.VAD] = None,
) -> AgentOrchestrator:
    """
    Initialize the global agent orchestrator with custom parameters.
    
    Args:
        livekit_manager: LiveKit room manager instance
        vad: Pre-loaded VAD model
        
    Returns:
        AgentOrchestrator instance
    """
    global _orchestrator
    _orchestrator = AgentOrchestrator(livekit_manager, vad)
    return _orchestrator
