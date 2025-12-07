# Sales Voice Agent Tests

This directory contains tests for the Sales Voice Agent, including unit tests and property-based tests.

## Test Types

### Unit Tests

Located in `test_agent.py`, these tests verify specific behaviors of the agent using LiveKit's testing framework.

### Property-Based Tests

Located in `test_database_properties.py`, these tests use Hypothesis to verify universal properties that should hold across all valid inputs.

## Running Tests

### Run All Tests

```bash
uv run pytest
```

### Run Only Unit Tests

```bash
uv run pytest -m "not property_test"
```

### Run Only Property Tests

```bash
uv run pytest -m property_test
```

### Run Specific Test File

```bash
uv run pytest tests/test_agent.py
uv run pytest tests/test_database_properties.py
```

### Run with Verbose Output

```bash
uv run pytest -v
```

### Run with Coverage

```bash
uv run pytest --cov=src --cov-report=html
```

## Property-Based Tests

Property-based tests verify universal properties using randomly generated test data. Each test runs 100 iterations by default.

### Property 25: Required Opportunity Fields

**File**: `tests/test_database_properties.py`

**Property**: For any saved opportunity record, it should contain values for: company_name, contact_name, contact_role, country, primary_need, current_software, pain_points, and next_step.

**Validates**: Requirements 13.4

**Prerequisites**:

1. Supabase database must be configured
2. Database schema must be applied (see `migrations/QUICKSTART.md`)
3. Environment variables must be set:
   - `SUPABASE_URL`: Your Supabase project URL
   - `SUPABASE_SERVICE_ROLE_KEY`: Your Supabase service role key

**Running the test**:

```bash
# Set environment variables
export SUPABASE_URL="https://your-project.supabase.co"
export SUPABASE_SERVICE_ROLE_KEY="your-service-role-key"

# Run the test
uv run pytest tests/test_database_properties.py::test_property_required_opportunity_fields -v
```

**If the test is skipped**:

- Check that environment variables are set correctly
- Verify database schema is applied (run `migrations/verify_schema.py`)
- See `migrations/QUICKSTART.md` for database setup instructions

## Test Configuration

Test configuration is in `pyproject.toml`:

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
markers = [
    "property_test: marks tests as property-based tests",
]
```

## Writing New Tests

### Unit Tests

Follow the pattern in `test_agent.py`:

- Use `@pytest.mark.asyncio` for async tests
- Use LiveKit's `AgentSession` for testing agent behavior
- Use `.judge()` to evaluate agent responses with LLM

### Property-Based Tests

Follow the pattern in `test_database_properties.py`:

- Use `@given()` decorator with Hypothesis strategies
- Use `@settings(max_examples=100, deadline=None)` for configuration
- Mark with `@pytest.mark.property_test`
- Include property number and validation comment
- Use smart generators that produce realistic test data

Example:

```python
from hypothesis import given, settings, strategies as st

@given(
    data=st.fixed_dictionaries({
        "field": st.text(min_size=1, max_size=100)
    })
)
@settings(max_examples=100, deadline=None)
@pytest.mark.property_test
def test_property_example(data):
    """
    Property X: Description

    Validates: Requirements Y.Z
    """
    # Test implementation
    pass
```

## Continuous Integration

All tests run automatically on every commit via GitHub Actions. Property tests run with 100 iterations in CI.

## Troubleshooting

### Tests are skipped

- Check environment variables are set
- Verify database schema is applied
- Check Supabase project is not paused

### Connection timeouts

- Verify internet connection
- Check Supabase project status
- Verify credentials are correct

### Import errors

- Run `uv sync` to install dependencies
- Check Python version (requires 3.9+)

## Additional Resources

- [Hypothesis Documentation](https://hypothesis.readthedocs.io/)
- [pytest Documentation](https://docs.pytest.org/)
- [LiveKit Agents Testing](https://docs.livekit.io/agents/build/testing/)
- [Project Design Document](../.kiro/specs/sales-voice-agent/design.md)
