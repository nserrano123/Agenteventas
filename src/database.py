"""
Supabase client wrapper with connection pooling, error handling, and retry logic.
"""

import logging
import os
from typing import Any, Optional

from supabase import Client, create_client

logger = logging.getLogger(__name__)


class SupabaseClient:
    """
    Wrapper for Supabase client with enhanced error handling and retry logic.
    
    This client provides:
    - Connection pooling through the underlying Supabase client
    - Automatic retry logic for transient failures
    - Structured error logging
    - Connection validation
    """

    def __init__(
        self,
        url: Optional[str] = None,
        key: Optional[str] = None,
        service_role_key: Optional[str] = None,
    ):
        """
        Initialize Supabase client.
        
        Args:
            url: Supabase project URL (defaults to SUPABASE_URL env var)
            key: Supabase anon/public key (defaults to SUPABASE_KEY env var)
            service_role_key: Supabase service role key for admin operations
                (defaults to SUPABASE_SERVICE_ROLE_KEY env var)
        """
        self.url = url or os.getenv("SUPABASE_URL")
        self.key = key or os.getenv("SUPABASE_KEY")
        self.service_role_key = service_role_key or os.getenv(
            "SUPABASE_SERVICE_ROLE_KEY"
        )

        if not self.url or not self.key:
            raise ValueError(
                "Supabase URL and key must be provided via parameters or environment variables"
            )

        # Create client - Supabase handles connection pooling internally
        self._client: Client = create_client(self.url, self.key)

        # Create service role client if key is available
        self._service_client: Optional[Client] = None
        if self.service_role_key:
            self._service_client = create_client(self.url, self.service_role_key)

        logger.info("Supabase client initialized", extra={"url": self.url})

    @property
    def client(self) -> Client:
        """Get the standard Supabase client."""
        return self._client

    @property
    def service_client(self) -> Client:
        """
        Get the service role client for admin operations.
        
        Raises:
            ValueError: If service role key was not provided
        """
        if not self._service_client:
            raise ValueError(
                "Service role client not available. Provide SUPABASE_SERVICE_ROLE_KEY."
            )
        return self._service_client

    async def health_check(self) -> bool:
        """
        Check if the Supabase connection is healthy.
        
        Returns:
            True if connection is healthy, False otherwise
        """
        try:
            # Try a simple query to verify connection
            result = self._client.table("opportunities").select("id").limit(1).execute()
            logger.debug("Supabase health check passed")
            return True
        except Exception as e:
            logger.error(
                f"Supabase health check failed: {e}",
                extra={"error_type": type(e).__name__},
            )
            return False

    async def execute_with_retry(
        self,
        operation: callable,
        max_retries: int = 3,
        base_delay: float = 1.0,
    ) -> Any:
        """
        Execute a Supabase operation with exponential backoff retry logic.
        
        Args:
            operation: Callable that performs the Supabase operation
            max_retries: Maximum number of retry attempts
            base_delay: Base delay in seconds for exponential backoff
            
        Returns:
            Result of the operation
            
        Raises:
            Exception: If all retry attempts fail
        """
        import asyncio

        last_exception = None

        for attempt in range(max_retries):
            try:
                result = operation()
                if attempt > 0:
                    logger.info(
                        f"Operation succeeded after {attempt + 1} attempts",
                        extra={"attempt": attempt + 1},
                    )
                return result
            except Exception as e:
                last_exception = e
                if attempt < max_retries - 1:
                    delay = base_delay * (2**attempt)
                    logger.warning(
                        f"Operation failed (attempt {attempt + 1}/{max_retries}), retrying in {delay}s",
                        extra={
                            "attempt": attempt + 1,
                            "max_retries": max_retries,
                            "delay": delay,
                            "error": str(e),
                            "error_type": type(e).__name__,
                        },
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(
                        f"Operation failed after {max_retries} attempts",
                        extra={
                            "max_retries": max_retries,
                            "error": str(e),
                            "error_type": type(e).__name__,
                        },
                    )

        raise last_exception


# Global instance for easy access
_supabase_client: Optional[SupabaseClient] = None


def get_supabase_client() -> SupabaseClient:
    """
    Get or create the global Supabase client instance.
    
    Returns:
        SupabaseClient instance
    """
    global _supabase_client
    if _supabase_client is None:
        _supabase_client = SupabaseClient()
    return _supabase_client


def init_supabase_client(
    url: Optional[str] = None,
    key: Optional[str] = None,
    service_role_key: Optional[str] = None,
) -> SupabaseClient:
    """
    Initialize the global Supabase client with custom parameters.
    
    Args:
        url: Supabase project URL
        key: Supabase anon/public key
        service_role_key: Supabase service role key
        
    Returns:
        SupabaseClient instance
    """
    global _supabase_client
    _supabase_client = SupabaseClient(url, key, service_role_key)
    return _supabase_client
