# SSL Certificate Configuration for Tests

## Issue

Property-based tests that connect to LiveKit Cloud may fail with SSL certificate verification errors on macOS:

```
ssl.SSLCertVerificationError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate
```

## Root Cause

Python on macOS does not automatically use the system's root CA certificates. This means HTTPS connections cannot verify SSL certificates by default.

## Solution: Install SSL Certificates

### Step 1: Install Certificates (Required)

Run the certificate installation script that comes with Python:

```bash
/Applications/Python\ 3.12/Install\ Certificates.command
```

Replace `3.12` with your Python version (e.g., `3.11`, `3.10`, etc.).

This script installs the `certifi` package and configures Python to use it for SSL certificate verification.

### Step 2: Verify Installation

After installing certificates, verify they work:

```bash
python3 -c "import ssl; import socket; ctx = ssl.create_default_context(); sock = socket.create_connection(('www.google.com', 443), timeout=5); ctx.wrap_socket(sock, server_hostname='www.google.com'); print('SSL certificates working!')"
```

If this prints "SSL certificates working!", your certificates are properly configured.

### Alternative: Install certifi Manually

If the Install Certificates script is not available:

```bash
uv pip install --upgrade certifi
```

Then set the SSL_CERT_FILE environment variable:

```bash
export SSL_CERT_FILE=$(python3 -c "import certifi; print(certifi.where())")
```

Add this to your shell profile (`~/.zshrc` or `~/.bashrc`) to make it permanent.

## Test Behavior

Tests that require SSL certificates will automatically skip with a clear message if certificates are not properly configured:

```
SKIPPED (SSL certificates not properly configured. On macOS, run: /Applications/Python 3.x/Install Certificates.command)
```

This allows the test suite to run without blocking on infrastructure issues while clearly documenting what needs to be fixed.

## Affected Tests

- `test_property_room_creation_and_token_generation` - Property test for LiveKit room creation and token generation (Task 8.3)
- `test_property_room_uniqueness` - Property test for room uniqueness across opportunities (Task 8.2)
- Integration tests in `TestLiveKitRoomManagerIntegration` class

## Implementation

The skip logic is implemented using a `@requires_ssl_certs` decorator that checks SSL certificate availability before running tests:

```python
@requires_ssl_certs
@pytest.mark.property_test
async def test_property_room_creation_and_token_generation(...):
    ...
```

The check attempts to make a real HTTPS connection to verify that SSL certificates can actually validate connections, not just that the SSL module is available.

## Why This Approach?

We use test skipping rather than disabling SSL verification because:

1. **Security**: Disabling SSL verification in code is a security risk and bad practice
2. **Production Parity**: Tests should run in conditions as close to production as possible
3. **Clear Feedback**: Skipped tests with clear messages guide developers to the fix
4. **One-Time Fix**: Installing certificates is a one-time setup that fixes the issue permanently

Once certificates are installed, all tests will run normally without any code changes needed.
