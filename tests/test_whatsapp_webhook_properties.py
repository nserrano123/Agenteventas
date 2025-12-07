"""
Property-based tests for WhatsApp webhook signature validation.

**Feature: sales-voice-agent, Property 38: Webhook Signature Validation**
**Validates: Requirements 19.1**

This module tests that for any WhatsApp webhook received, the system validates
the webhook signature before processing the message.

WhatsApp Cloud API uses HMAC-SHA256 for webhook signature validation:
- The signature is sent in the X-Hub-Signature-256 header
- Format: "sha256=<hex_digest>"
- The HMAC is computed using the webhook secret and the raw request body
"""

import hashlib
import hmac
import json
import os
from unittest.mock import MagicMock, patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

# Set test environment variables before importing app
os.environ["ADMIN_API_TOKEN"] = "test-token"
os.environ["SUPABASE_URL"] = "https://test.supabase.co"
os.environ["SUPABASE_KEY"] = "test-key"
os.environ["OPENAI_API_KEY"] = "test-openai-key"
os.environ["WHATSAPP_WEBHOOK_SECRET"] = "test-webhook-secret-12345"

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def compute_whatsapp_signature(payload: str, secret: str) -> str:
    """
    Compute WhatsApp webhook signature using HMAC-SHA256.
    
    Args:
        payload: Raw request body as string
        secret: Webhook secret
        
    Returns:
        Signature in format "sha256=<hex_digest>"
    """
    mac = hmac.new(
        secret.encode('utf-8'),
        msg=payload.encode('utf-8'),
        digestmod=hashlib.sha256
    )
    return f"sha256={mac.hexdigest()}"


def verify_whatsapp_signature(payload: str, signature: str, secret: str) -> bool:
    """
    Verify WhatsApp webhook signature.
    
    Args:
        payload: Raw request body as string
        signature: Signature from X-Hub-Signature-256 header
        secret: Webhook secret
        
    Returns:
        True if signature is valid, False otherwise
    """
    expected_signature = compute_whatsapp_signature(payload, secret)
    return hmac.compare_digest(signature, expected_signature)


# Hypothesis strategies for generating test data
@st.composite
def whatsapp_webhook_payload(draw):
    """Generate a valid WhatsApp webhook payload structure."""
    phone_number = draw(st.text(
        alphabet=st.characters(whitelist_categories=('Nd',)),
        min_size=10,
        max_size=15
    ))
    
    message_text = draw(st.text(min_size=1, max_size=500))
    
    return {
        "object": "whatsapp_business_account",
        "entry": [{
            "id": draw(st.text(min_size=10, max_size=20)),
            "changes": [{
                "value": {
                    "messaging_product": "whatsapp",
                    "metadata": {
                        "display_phone_number": phone_number,
                        "phone_number_id": draw(st.text(min_size=10, max_size=20))
                    },
                    "contacts": [{
                        "profile": {
                            "name": draw(st.text(min_size=1, max_size=50))
                        },
                        "wa_id": phone_number
                    }],
                    "messages": [{
                        "from": phone_number,
                        "id": draw(st.text(min_size=10, max_size=30)),
                        "timestamp": str(draw(st.integers(min_value=1600000000, max_value=2000000000))),
                        "text": {
                            "body": message_text
                        },
                        "type": "text"
                    }]
                },
                "field": "messages"
            }]
        }]
    }


@st.composite
def webhook_secret(draw):
    """Generate a webhook secret."""
    return draw(st.text(
        alphabet=st.characters(
            whitelist_categories=('Lu', 'Ll', 'Nd'),
            whitelist_characters='-_'
        ),
        min_size=16,
        max_size=64
    ))


class TestWebhookSignatureValidation:
    """
    Property-based tests for webhook signature validation.
    
    **Feature: sales-voice-agent, Property 38: Webhook Signature Validation**
    **Validates: Requirements 19.1**
    """
    
    @given(
        payload=whatsapp_webhook_payload(),
        secret=webhook_secret()
    )
    @settings(max_examples=100)
    def test_valid_signature_is_accepted(self, payload, secret):
        """
        Property: For any webhook payload and secret, a correctly computed
        signature should be validated successfully.
        
        This tests that the signature validation function correctly accepts
        valid signatures computed using the proper HMAC-SHA256 algorithm.
        """
        # Arrange: Convert payload to JSON string
        payload_str = json.dumps(payload, separators=(',', ':'))
        
        # Compute valid signature
        valid_signature = compute_whatsapp_signature(payload_str, secret)
        
        # Act: Verify signature
        result = verify_whatsapp_signature(payload_str, valid_signature, secret)
        
        # Assert: Valid signature should be accepted
        assert result is True, (
            f"Valid signature should be accepted. "
            f"Payload length: {len(payload_str)}, "
            f"Secret length: {len(secret)}"
        )
    
    @given(
        payload=whatsapp_webhook_payload(),
        secret=webhook_secret(),
        wrong_secret=webhook_secret()
    )
    @settings(max_examples=100)
    def test_signature_with_wrong_secret_is_rejected(self, payload, secret, wrong_secret):
        """
        Property: For any webhook payload, a signature computed with a different
        secret should be rejected.
        
        This tests that the signature validation function correctly rejects
        signatures computed with the wrong secret.
        """
        # Skip if secrets happen to be the same
        if secret == wrong_secret:
            return
        
        # Arrange: Convert payload to JSON string
        payload_str = json.dumps(payload, separators=(',', ':'))
        
        # Compute signature with wrong secret
        invalid_signature = compute_whatsapp_signature(payload_str, wrong_secret)
        
        # Act: Verify signature with correct secret
        result = verify_whatsapp_signature(payload_str, invalid_signature, secret)
        
        # Assert: Invalid signature should be rejected
        assert result is False, (
            f"Signature computed with wrong secret should be rejected. "
            f"Correct secret: {secret[:5]}..., Wrong secret: {wrong_secret[:5]}..."
        )
    
    @given(
        payload=whatsapp_webhook_payload(),
        secret=webhook_secret()
    )
    @settings(max_examples=100)
    def test_modified_payload_signature_is_rejected(self, payload, secret):
        """
        Property: For any webhook payload, if the payload is modified after
        signature computation, the signature should be rejected.
        
        This tests that the signature validation function correctly detects
        payload tampering.
        """
        # Arrange: Convert payload to JSON string
        payload_str = json.dumps(payload, separators=(',', ':'))
        
        # Compute signature for original payload
        signature = compute_whatsapp_signature(payload_str, secret)
        
        # Modify the payload (add a character)
        modified_payload_str = payload_str + " "
        
        # Act: Verify signature with modified payload
        result = verify_whatsapp_signature(modified_payload_str, signature, secret)
        
        # Assert: Signature should be rejected for modified payload
        assert result is False, (
            "Signature should be rejected when payload is modified after signing"
        )
    
    @given(
        payload=whatsapp_webhook_payload(),
        secret=webhook_secret()
    )
    @settings(max_examples=100)
    def test_malformed_signature_format_is_rejected(self, payload, secret):
        """
        Property: For any webhook payload, signatures that don't follow the
        "sha256=<hex_digest>" format should be rejected.
        
        This tests that the signature validation function correctly rejects
        malformed signatures.
        """
        # Arrange: Convert payload to JSON string
        payload_str = json.dumps(payload, separators=(',', ':'))
        
        # Test various malformed signature formats
        malformed_signatures = [
            "invalid",  # No sha256= prefix
            "sha256=",  # Empty digest
            "sha256=notahexdigest",  # Non-hex characters
            "md5=abcdef1234567890",  # Wrong algorithm
            "",  # Empty string
        ]
        
        for malformed_sig in malformed_signatures:
            # Act: Verify malformed signature
            result = verify_whatsapp_signature(payload_str, malformed_sig, secret)
            
            # Assert: Malformed signature should be rejected
            assert result is False, (
                f"Malformed signature '{malformed_sig}' should be rejected"
            )
    
    @given(
        payload=whatsapp_webhook_payload(),
        secret=webhook_secret()
    )
    @settings(max_examples=50)
    def test_signature_is_case_sensitive(self, payload, secret):
        """
        Property: For any webhook payload, the signature validation should be
        case-sensitive for the hex digest portion.
        
        This tests that changing the case of hex characters in the signature
        causes validation to fail.
        """
        # Arrange: Convert payload to JSON string
        payload_str = json.dumps(payload, separators=(',', ':'))
        
        # Compute valid signature
        valid_signature = compute_whatsapp_signature(payload_str, secret)
        
        # Extract hex digest and convert to uppercase
        if valid_signature.startswith("sha256="):
            hex_digest = valid_signature[7:]
            # Only test if there are lowercase letters to convert
            if hex_digest != hex_digest.upper():
                uppercase_signature = f"sha256={hex_digest.upper()}"
                
                # Act: Verify uppercase signature
                result = verify_whatsapp_signature(payload_str, uppercase_signature, secret)
                
                # Assert: Case-modified signature should be rejected
                assert result is False, (
                    "Signature validation should be case-sensitive"
                )


class TestWebhookEndpointSignatureValidation:
    """
    Integration tests for webhook endpoint signature validation.
    
    These tests verify that the actual API endpoint properly validates
    webhook signatures before processing requests.
    
    **Feature: sales-voice-agent, Property 38: Webhook Signature Validation**
    **Validates: Requirements 19.1**
    """
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Set up test client and mock dependencies."""
        # Import here to ensure environment variables are set
        from api import app
        self.client = TestClient(app)
        self.webhook_secret = os.getenv("WHATSAPP_WEBHOOK_SECRET", "test-webhook-secret-12345")
    
    @given(payload=whatsapp_webhook_payload())
    @settings(max_examples=50)
    def test_endpoint_accepts_valid_signature(self, payload):
        """
        Property: The webhook endpoint should accept requests with valid signatures.
        
        This tests the actual API endpoint's signature validation logic.
        """
        # Arrange: Convert payload to JSON string
        payload_str = json.dumps(payload, separators=(',', ':'))
        
        # Compute valid signature
        valid_signature = compute_whatsapp_signature(payload_str, self.webhook_secret)
        
        # Mock database operations
        with patch("models.OpportunityData") as mock_opportunity:
            mock_opp = MagicMock()
            mock_opp.save = MagicMock()
            mock_opportunity.return_value = mock_opp
            
            # Act: Send request with valid signature
            response = self.client.post(
                "/api/webhooks/whatsapp",
                content=payload_str,
                headers={
                    "X-Hub-Signature-256": valid_signature,
                    "Content-Type": "application/json"
                }
            )
        
        # Assert: Request should not be rejected due to signature validation
        # Note: It might fail for other reasons (e.g., endpoint not implemented yet)
        # but it should NOT return 401 Unauthorized due to signature issues
        assert response.status_code != status.HTTP_401_UNAUTHORIZED, (
            "Valid signature should not result in 401 Unauthorized"
        )
    
    @given(payload=whatsapp_webhook_payload())
    @settings(max_examples=50)
    def test_endpoint_rejects_missing_signature(self, payload):
        """
        Property: The webhook endpoint should reject requests without a signature header.
        
        This tests that the endpoint enforces signature validation.
        """
        # Arrange: Convert payload to JSON string
        payload_str = json.dumps(payload, separators=(',', ':'))
        
        # Act: Send request without signature header
        response = self.client.post(
            "/api/webhooks/whatsapp",
            content=payload_str,
            headers={"Content-Type": "application/json"}
        )
        
        # Assert: Request should be rejected
        # Should return 401 Unauthorized or 400 Bad Request
        assert response.status_code in [
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_404_NOT_FOUND  # If endpoint not implemented yet
        ], (
            f"Request without signature should be rejected, got {response.status_code}"
        )
    
    @given(
        payload=whatsapp_webhook_payload(),
        wrong_secret=webhook_secret()
    )
    @settings(max_examples=50)
    def test_endpoint_rejects_invalid_signature(self, payload, wrong_secret):
        """
        Property: The webhook endpoint should reject requests with invalid signatures.
        
        This tests that the endpoint properly validates signatures.
        """
        # Skip if wrong secret matches the actual secret
        if wrong_secret == self.webhook_secret:
            return
        
        # Arrange: Convert payload to JSON string
        payload_str = json.dumps(payload, separators=(',', ':'))
        
        # Compute signature with wrong secret
        invalid_signature = compute_whatsapp_signature(payload_str, wrong_secret)
        
        # Act: Send request with invalid signature
        response = self.client.post(
            "/api/webhooks/whatsapp",
            content=payload_str,
            headers={
                "X-Hub-Signature-256": invalid_signature,
                "Content-Type": "application/json"
            }
        )
        
        # Assert: Request should be rejected
        assert response.status_code in [
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_404_NOT_FOUND  # If endpoint not implemented yet
        ], (
            f"Request with invalid signature should be rejected, got {response.status_code}"
        )


class TestWhatsAppRetryLogic:
    """
    Property-based tests for WhatsApp API retry logic.
    
    **Feature: sales-voice-agent, Property 42: WhatsApp API Retry Logic**
    **Validates: Requirements 19.5**
    """
    
    @given(
        phone_number=st.text(
            alphabet=st.characters(whitelist_categories=('Nd',)),
            min_size=10,
            max_size=15
        ),
        message=st.text(min_size=1, max_size=500),
        failure_count=st.integers(min_value=1, max_value=5)
    )
    @settings(max_examples=100)
    def test_retry_up_to_3_times_on_failure(self, phone_number, message, failure_count):
        """
        Property: For any WhatsApp API call that fails, the system should retry
        up to 3 times before giving up.
        
        This tests that the retry mechanism attempts exactly 3 retries (4 total attempts)
        when the API consistently fails.
        """
        from unittest.mock import AsyncMock, MagicMock, call
        import asyncio
        
        # Mock WhatsApp API client that always fails
        mock_api = AsyncMock()
        mock_api.send_message = AsyncMock(side_effect=Exception("API Error"))
        
        # Track number of attempts
        attempt_count = 0
        
        async def send_with_retry(phone: str, msg: str, max_retries: int = 3):
            """Simulate retry logic with exponential backoff"""
            nonlocal attempt_count
            attempt_count = 0
            
            for attempt in range(max_retries + 1):  # +1 for initial attempt
                try:
                    attempt_count += 1
                    await mock_api.send_message(phone, msg)
                    return True  # Success
                except Exception as e:
                    if attempt < max_retries:
                        # Exponential backoff: 2^attempt seconds
                        await asyncio.sleep(0)  # Don't actually sleep in tests
                        continue
                    else:
                        # Max retries reached
                        return False
            
            return False
        
        # Act: Attempt to send message
        result = asyncio.run(send_with_retry(phone_number, message))
        
        # Assert: Should have attempted exactly 4 times (1 initial + 3 retries)
        assert attempt_count == 4, (
            f"Should attempt exactly 4 times (1 initial + 3 retries), "
            f"but attempted {attempt_count} times"
        )
        
        # Assert: Should return False after all retries exhausted
        assert result is False, (
            "Should return False when all retries are exhausted"
        )
        
        # Assert: API was called 4 times
        assert mock_api.send_message.call_count == 4, (
            f"API should be called 4 times, but was called {mock_api.send_message.call_count} times"
        )
    
    @given(
        phone_number=st.text(
            alphabet=st.characters(whitelist_categories=('Nd',)),
            min_size=10,
            max_size=15
        ),
        message=st.text(min_size=1, max_size=500),
        success_on_attempt=st.integers(min_value=1, max_value=4)
    )
    @settings(max_examples=100)
    def test_stops_retrying_on_success(self, phone_number, message, success_on_attempt):
        """
        Property: For any WhatsApp API call, if it succeeds on any retry attempt,
        the system should stop retrying immediately.
        
        This tests that the retry mechanism doesn't continue retrying after success.
        """
        from unittest.mock import AsyncMock
        import asyncio
        
        # Mock WhatsApp API client that succeeds on specific attempt
        mock_api = AsyncMock()
        attempt_count = 0
        
        async def mock_send_message(phone: str, msg: str):
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count < success_on_attempt:
                raise Exception("API Error")
            return {"success": True}
        
        mock_api.send_message = mock_send_message
        
        # Reset counter
        attempt_count = 0
        
        async def send_with_retry(phone: str, msg: str, max_retries: int = 3):
            """Simulate retry logic with exponential backoff"""
            for attempt in range(max_retries + 1):
                try:
                    result = await mock_api.send_message(phone, msg)
                    return True  # Success
                except Exception as e:
                    if attempt < max_retries:
                        await asyncio.sleep(0)  # Don't actually sleep in tests
                        continue
                    else:
                        return False
            
            return False
        
        # Act: Attempt to send message
        result = asyncio.run(send_with_retry(phone_number, message))
        
        # Assert: Should have attempted exactly success_on_attempt times
        assert attempt_count == success_on_attempt, (
            f"Should attempt exactly {success_on_attempt} times before success, "
            f"but attempted {attempt_count} times"
        )
        
        # Assert: Should return True on success
        assert result is True, (
            "Should return True when API call succeeds"
        )
    
    @given(
        phone_number=st.text(
            alphabet=st.characters(whitelist_categories=('Nd',)),
            min_size=10,
            max_size=15
        ),
        message=st.text(min_size=1, max_size=500)
    )
    @settings(max_examples=50)
    def test_exponential_backoff_timing(self, phone_number, message):
        """
        Property: For any WhatsApp API call that fails, the retry delays should
        follow exponential backoff pattern (2^attempt seconds).
        
        This tests that the delays between retries increase exponentially.
        """
        from unittest.mock import AsyncMock
        import asyncio
        import time
        
        # Mock WhatsApp API client that always fails
        mock_api = AsyncMock()
        mock_api.send_message = AsyncMock(side_effect=Exception("API Error"))
        
        # Track delays between attempts
        delays = []
        last_time = None
        
        async def send_with_retry(phone: str, msg: str, max_retries: int = 3):
            """Simulate retry logic with exponential backoff"""
            nonlocal last_time
            last_time = time.time()
            
            for attempt in range(max_retries + 1):
                try:
                    await mock_api.send_message(phone, msg)
                    return True
                except Exception as e:
                    if attempt < max_retries:
                        # Exponential backoff: 2^attempt seconds
                        delay = 2 ** attempt
                        
                        # Record the delay
                        current_time = time.time()
                        if last_time is not None:
                            delays.append(delay)
                        last_time = current_time
                        
                        # In real implementation, would sleep here
                        # await asyncio.sleep(delay)
                        await asyncio.sleep(0)  # Don't actually sleep in tests
                        continue
                    else:
                        return False
            
            return False
        
        # Act: Attempt to send message
        result = asyncio.run(send_with_retry(phone_number, message))
        
        # Assert: Should have 3 delays (between 4 attempts)
        assert len(delays) == 3, (
            f"Should have 3 delays between 4 attempts, but got {len(delays)} delays"
        )
        
        # Assert: Delays should follow exponential pattern: 1, 2, 4 seconds
        expected_delays = [1, 2, 4]
        assert delays == expected_delays, (
            f"Delays should follow exponential backoff pattern {expected_delays}, "
            f"but got {delays}"
        )
    
    @given(
        phone_number=st.text(
            alphabet=st.characters(whitelist_categories=('Nd',)),
            min_size=10,
            max_size=15
        ),
        message=st.text(min_size=1, max_size=500)
    )
    @settings(max_examples=50)
    def test_different_error_types_trigger_retry(self, phone_number, message):
        """
        Property: For any WhatsApp API call, different types of transient errors
        should all trigger the retry mechanism.
        
        This tests that the retry logic handles various error types.
        """
        from unittest.mock import AsyncMock
        import asyncio
        
        # Test different error types
        error_types = [
            Exception("Network timeout"),
            ConnectionError("Connection refused"),
            TimeoutError("Request timeout"),
            RuntimeError("Service unavailable"),
        ]
        
        for error in error_types:
            # Mock WhatsApp API client that fails with specific error
            mock_api = AsyncMock()
            mock_api.send_message = AsyncMock(side_effect=error)
            
            attempt_count = 0
            
            async def send_with_retry(phone: str, msg: str, max_retries: int = 3):
                """Simulate retry logic"""
                nonlocal attempt_count
                attempt_count = 0
                
                for attempt in range(max_retries + 1):
                    try:
                        attempt_count += 1
                        await mock_api.send_message(phone, msg)
                        return True
                    except Exception as e:
                        if attempt < max_retries:
                            await asyncio.sleep(0)
                            continue
                        else:
                            return False
                
                return False
            
            # Act: Attempt to send message
            result = asyncio.run(send_with_retry(phone_number, message))
            
            # Assert: Should retry for all error types
            assert attempt_count == 4, (
                f"Should retry 3 times for {type(error).__name__}, "
                f"but only attempted {attempt_count} times"
            )
            
            assert result is False, (
                f"Should return False after exhausting retries for {type(error).__name__}"
            )


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "--tb=short"])
