"""
LiveKit room management with room creation, token generation, and cleanup.

This module provides the LiveKitRoomManager class for managing LiveKit rooms
and access tokens for voice sessions.
"""

import logging
import os
from typing import Optional
from uuid import UUID

from livekit import api

logger = logging.getLogger(__name__)


class LiveKitRoomManager:
    """
    Manages LiveKit rooms and access tokens for voice sessions.
    
    This class provides:
    - Unique room creation per opportunity
    - Secure access token generation
    - Room cleanup and resource management
    
    Validates:
        Requirements 1.2, 1.3, 3.1, 3.6
    """

    def __init__(
        self,
        url: Optional[str] = None,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
    ):
        """
        Initialize LiveKit room manager.
        
        Args:
            url: LiveKit server URL (defaults to LIVEKIT_URL env var)
            api_key: LiveKit API key (defaults to LIVEKIT_API_KEY env var)
            api_secret: LiveKit API secret (defaults to LIVEKIT_API_SECRET env var)
            
        Raises:
            ValueError: If required credentials are not provided
            
        Note:
            If you encounter SSL certificate verification errors on macOS, run:
            /Applications/Python 3.x/Install Certificates.command
        """
        self.url = url or os.getenv("LIVEKIT_URL")
        self.api_key = api_key or os.getenv("LIVEKIT_API_KEY")
        self.api_secret = api_secret or os.getenv("LIVEKIT_API_SECRET")

        if not self.url or not self.api_key or not self.api_secret:
            raise ValueError(
                "LiveKit URL, API key, and API secret must be provided via "
                "parameters or environment variables (LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET)"
            )

        # Create LiveKit API client
        self._api = api.LiveKitAPI(
            url=self.url,
            api_key=self.api_key,
            api_secret=self.api_secret,
        )

        logger.info(
            "LiveKit room manager initialized",
            extra={"livekit_url": self.url},
        )

    async def create_room(
        self,
        opportunity_id: UUID,
        channel: str = "web",
        empty_timeout: int = 300,
        max_participants: int = 10,
    ) -> str:
        """
        Create a unique LiveKit room for an opportunity.
        
        Room names follow the pattern: {channel}-{opportunity_id}
        This ensures uniqueness per opportunity (Requirement 3.1).
        
        Args:
            opportunity_id: UUID of the opportunity
            channel: Channel type (web, whatsapp, pstn)
            empty_timeout: Seconds before empty room is closed (default: 300)
            max_participants: Maximum number of participants (default: 10)
            
        Returns:
            Room name (string)
            
        Raises:
            Exception: If room creation fails
            
        Validates:
            Requirements 1.2, 3.1
        """
        # Generate unique room name based on channel and opportunity ID
        room_name = f"{channel}-{str(opportunity_id)}"

        try:
            # Create room with configuration
            room = await self._api.room.create_room(
                api.CreateRoomRequest(
                    name=room_name,
                    empty_timeout=empty_timeout,
                    max_participants=max_participants,
                )
            )

            logger.info(
                "LiveKit room created successfully",
                extra={
                    "room_name": room_name,
                    "opportunity_id": str(opportunity_id),
                    "channel": channel,
                    "empty_timeout": empty_timeout,
                    "max_participants": max_participants,
                },
            )

            return room.name

        except Exception as e:
            logger.error(
                f"Failed to create LiveKit room: {e}",
                extra={
                    "room_name": room_name,
                    "opportunity_id": str(opportunity_id),
                    "channel": channel,
                    "error_type": type(e).__name__,
                },
            )
            raise

    async def generate_token(
        self,
        room_name: str,
        participant_identity: str,
        participant_name: Optional[str] = None,
        metadata: Optional[str] = None,
        ttl: int = 3600,
    ) -> str:
        """
        Generate a secure access token for a participant to join a room.
        
        Args:
            room_name: Name of the room to join
            participant_identity: Unique identifier for the participant
            participant_name: Display name for the participant (optional)
            metadata: Additional metadata as JSON string (optional)
            ttl: Token time-to-live in seconds (default: 3600 = 1 hour)
            
        Returns:
            JWT access token (string)
            
        Validates:
            Requirements 1.3
        """
        try:
            # Create access token with appropriate grants
            token = api.AccessToken(
                api_key=self.api_key,
                api_secret=self.api_secret,
            )

            # Set token grants
            token.with_identity(participant_identity)
            token.with_name(participant_name or participant_identity)
            token.with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=True,
                )
            )

            # Set metadata if provided
            if metadata:
                token.with_metadata(metadata)

            # Set TTL
            token.with_ttl(ttl)

            # Generate JWT
            jwt_token = token.to_jwt()

            logger.info(
                "Access token generated successfully",
                extra={
                    "room_name": room_name,
                    "participant_identity": participant_identity,
                    "ttl": ttl,
                },
            )

            return jwt_token

        except Exception as e:
            logger.error(
                f"Failed to generate access token: {e}",
                extra={
                    "room_name": room_name,
                    "participant_identity": participant_identity,
                    "error_type": type(e).__name__,
                },
            )
            raise

    async def delete_room(self, room_name: str) -> bool:
        """
        Delete a LiveKit room and release resources.
        
        This method ensures proper cleanup when a voice session ends.
        
        Args:
            room_name: Name of the room to delete
            
        Returns:
            True if room was deleted successfully
            
        Raises:
            Exception: If room deletion fails
            
        Validates:
            Requirements 3.6
        """
        try:
            await self._api.room.delete_room(
                api.DeleteRoomRequest(room=room_name)
            )

            logger.info(
                "LiveKit room deleted successfully",
                extra={"room_name": room_name},
            )

            return True

        except Exception as e:
            logger.error(
                f"Failed to delete LiveKit room: {e}",
                extra={
                    "room_name": room_name,
                    "error_type": type(e).__name__,
                },
            )
            raise

    async def list_rooms(self) -> list:
        """
        List all active LiveKit rooms.
        
        Returns:
            List of room objects
        """
        try:
            response = await self._api.room.list_rooms(api.ListRoomsRequest())

            logger.debug(
                f"Listed {len(response.rooms)} active rooms",
                extra={"room_count": len(response.rooms)},
            )

            return response.rooms

        except Exception as e:
            logger.error(
                f"Failed to list rooms: {e}",
                extra={"error_type": type(e).__name__},
            )
            raise

    async def get_room(self, room_name: str) -> Optional[api.Room]:
        """
        Get information about a specific room.
        
        Args:
            room_name: Name of the room
            
        Returns:
            Room object or None if not found
        """
        try:
            response = await self._api.room.list_rooms(
                api.ListRoomsRequest(names=[room_name])
            )

            if response.rooms:
                logger.debug(
                    "Room found",
                    extra={"room_name": room_name},
                )
                return response.rooms[0]

            logger.debug(
                "Room not found",
                extra={"room_name": room_name},
            )
            return None

        except Exception as e:
            logger.error(
                f"Failed to get room: {e}",
                extra={
                    "room_name": room_name,
                    "error_type": type(e).__name__,
                },
            )
            raise

    async def close(self):
        """
        Close the LiveKit API client and release resources.
        """
        try:
            await self._api.aclose()
            logger.info("LiveKit room manager closed")
        except Exception as e:
            logger.error(
                f"Error closing LiveKit room manager: {e}",
                extra={"error_type": type(e).__name__},
            )


# Global instance for easy access
_livekit_manager: Optional[LiveKitRoomManager] = None


def get_livekit_manager() -> LiveKitRoomManager:
    """
    Get or create the global LiveKit room manager instance.
    
    Returns:
        LiveKitRoomManager instance
    """
    global _livekit_manager
    if _livekit_manager is None:
        _livekit_manager = LiveKitRoomManager()
    return _livekit_manager


def init_livekit_manager(
    url: Optional[str] = None,
    api_key: Optional[str] = None,
    api_secret: Optional[str] = None,
) -> LiveKitRoomManager:
    """
    Initialize the global LiveKit room manager with custom parameters.
    
    Args:
        url: LiveKit server URL
        api_key: LiveKit API key
        api_secret: LiveKit API secret
        
    Returns:
        LiveKitRoomManager instance
    """
    global _livekit_manager
    _livekit_manager = LiveKitRoomManager(url, api_key, api_secret)
    return _livekit_manager
