# Property-Based Tests for Sales Voice Agent

## Overview

This directory contains property-based tests that verify universal properties of the Sales Voice Agent system using Hypothesis.

## Running Property Tests

### Prerequisites

Before running property tests that interact with the database, you must:

1. **Apply database migrations** - See `migrations/QUICKSTART.md` for instructions
2. **Configure Supabase credentials** - Ensure `.env` has valid `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`

### Run All Property Tests

```bash
uv run pytest -m property_test
```

### Run Specific Property Test

```bash
# Property 22: Opportunity Record Creation
uv run pytest tests/test_database_properties.py::test_property_opportunity_record_creation -v

# Property 25: Required Opportunity Fields
uv run pytest tests/test_database_properties.py::test_property_required_opportunity_fields -v
```

### Run with More Examples

By default, each property test runs 100 examples. To run more:

```bash
uv run pytest -m property_test --hypothesis-profile=more-examples
```

## Property Tests

### test_property_opportunity_record_creation

**Feature**: sales-voice-agent, Property 22  
**Validates**: Requirements 13.1

Tests that for any completed mandatory data collection, the system creates an opportunity record in Supabase with a unique UUID.

**What it tests**:

- Opportunity records are created with valid UUIDs
- Records can be persisted to Supabase
- Records can be retrieved after creation
- Mandatory fields are correctly stored

### test_property_required_opportunity_fields

**Feature**: sales-voice-agent, Property 25  
**Validates**: Requirements 13.4

Tests that for any saved opportunity record, it contains all required fields: company_name, contact_name, contact_role, country, primary_need, current_software, pain_points, and next_step.

## Test Skipping

Tests will automatically skip if:

- Supabase credentials are not configured
- Database schema has not been applied
- Database connection fails

This is expected behavior and allows tests to run in CI/CD environments where the database may not be available.

## Troubleshooting

### Tests are skipped

If you see "SKIPPED" for property tests:

1. Check that `.env` has valid Supabase credentials
2. Verify migrations have been applied: `uv run python migrations/verify_schema.py`
3. Apply migrations if needed (see `migrations/QUICKSTART.md`)

### Tests fail with connection errors

- Ensure your Supabase project is not paused (free tier pauses after inactivity)
- Check that `SUPABASE_SERVICE_ROLE_KEY` is set (not just `SUPABASE_KEY`)
- Verify your internet connection

### Tests fail with schema errors

Run the schema verification:

```bash
uv run python migrations/verify_schema.py
```

If tables are missing, apply migrations using the Supabase dashboard or CLI.

## Writing New Property Tests

When adding new property tests:

1. Add a comment with the property number and requirement: `# Feature: sales-voice-agent, Property X: Name`
2. Add validation comment: `# Validates: Requirements X.Y`
3. Use `@pytest.mark.property_test` decorator
4. Use `@settings(max_examples=100, deadline=None)` for database tests
5. Use Hypothesis strategies from the existing generators
6. Clean up test data in a `finally` block
7. Document the test in this README
