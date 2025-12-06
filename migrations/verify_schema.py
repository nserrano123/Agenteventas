#!/usr/bin/env python3
"""
Script to verify that database schema has been correctly applied.

Usage:
    python migrations/verify_schema.py

Environment variables required:
    SUPABASE_URL: Your Supabase project URL
    SUPABASE_KEY: Your Supabase service role key
"""

import os
import sys
from supabase import create_client, Client


def get_supabase_client() -> Client:
    """Create and return a Supabase client."""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")

    if not url or not key:
        print("Error: SUPABASE_URL and SUPABASE_KEY environment variables must be set")
        sys.exit(1)

    return create_client(url, key)


def verify_table_exists(client: Client, table_name: str) -> bool:
    """Verify that a table exists by attempting to query it."""
    try:
        # Try to query the table with a limit of 0 (no data returned)
        result = client.table(table_name).select("*").limit(0).execute()
        return True
    except Exception as e:
        print(f"  ✗ Table '{table_name}' not found or not accessible")
        print(f"    Error: {e}")
        return False


def verify_schema(client: Client) -> bool:
    """Verify that all required tables exist."""
    print("\nVerifying database schema...")
    print("=" * 60)

    tables = [
        "opportunities",
        "conversations",
        "context_documents",
        "context_embeddings",
    ]

    all_exist = True
    for table in tables:
        if verify_table_exists(client, table):
            print(f"  ✓ Table '{table}' exists")
        else:
            all_exist = False

    return all_exist


def test_insert_and_delete(client: Client) -> bool:
    """Test basic CRUD operations on opportunities table."""
    print("\nTesting basic CRUD operations...")
    print("=" * 60)

    try:
        # Test insert
        print("  Testing INSERT...")
        test_data = {
            "source": "web",
            "company_name": "Test Company",
            "country": "Test Country",
            "language_code": "es",
        }

        result = client.table("opportunities").insert(test_data).execute()
        if not result.data:
            print("  ✗ INSERT failed: No data returned")
            return False

        opportunity_id = result.data[0]["id"]
        print(f"  ✓ INSERT successful (ID: {opportunity_id})")

        # Test select
        print("  Testing SELECT...")
        result = client.table("opportunities").select("*").eq("id", opportunity_id).execute()
        if not result.data:
            print("  ✗ SELECT failed: No data returned")
            return False
        print(f"  ✓ SELECT successful")

        # Test update
        print("  Testing UPDATE...")
        result = (
            client.table("opportunities")
            .update({"company_name": "Updated Test Company"})
            .eq("id", opportunity_id)
            .execute()
        )
        if not result.data:
            print("  ✗ UPDATE failed: No data returned")
            return False
        print(f"  ✓ UPDATE successful")

        # Test delete
        print("  Testing DELETE...")
        result = client.table("opportunities").delete().eq("id", opportunity_id).execute()
        print(f"  ✓ DELETE successful")

        return True

    except Exception as e:
        print(f"  ✗ CRUD test failed: {e}")
        return False


def test_foreign_key_relationship(client: Client) -> bool:
    """Test foreign key relationship between opportunities and conversations."""
    print("\nTesting foreign key relationships...")
    print("=" * 60)

    try:
        # Create an opportunity
        print("  Creating test opportunity...")
        opp_data = {
            "source": "web",
            "company_name": "FK Test Company",
            "language_code": "en",
        }
        opp_result = client.table("opportunities").insert(opp_data).execute()
        opportunity_id = opp_result.data[0]["id"]
        print(f"  ✓ Opportunity created (ID: {opportunity_id})")

        # Create a conversation linked to the opportunity
        print("  Creating linked conversation...")
        conv_data = {
            "opportunity_id": opportunity_id,
            "channel": "web",
            "language_code": "en",
            "transcript_text": "Test transcript",
        }
        conv_result = client.table("conversations").insert(conv_data).execute()
        conversation_id = conv_result.data[0]["id"]
        print(f"  ✓ Conversation created (ID: {conversation_id})")

        # Delete the opportunity (should cascade to conversation)
        print("  Testing CASCADE DELETE...")
        client.table("opportunities").delete().eq("id", opportunity_id).execute()

        # Verify conversation was also deleted
        conv_check = (
            client.table("conversations").select("*").eq("id", conversation_id).execute()
        )
        if conv_check.data:
            print("  ✗ CASCADE DELETE failed: Conversation still exists")
            # Clean up
            client.table("conversations").delete().eq("id", conversation_id).execute()
            return False

        print("  ✓ CASCADE DELETE successful")
        return True

    except Exception as e:
        print(f"  ✗ Foreign key test failed: {e}")
        return False


def main():
    """Main function to verify schema."""
    print("Sales Voice Agent - Schema Verification Tool")
    print("=" * 60)

    # Get Supabase client
    try:
        client = get_supabase_client()
        print("✓ Connected to Supabase")
    except Exception as e:
        print(f"✗ Failed to connect to Supabase: {e}")
        sys.exit(1)

    # Run verification tests
    schema_ok = verify_schema(client)
    crud_ok = test_insert_and_delete(client)
    fk_ok = test_foreign_key_relationship(client)

    # Summary
    print("\n" + "=" * 60)
    print("VERIFICATION SUMMARY")
    print("=" * 60)
    print(f"Schema verification: {'✓ PASS' if schema_ok else '✗ FAIL'}")
    print(f"CRUD operations:     {'✓ PASS' if crud_ok else '✗ FAIL'}")
    print(f"Foreign keys:        {'✓ PASS' if fk_ok else '✗ FAIL'}")
    print("=" * 60)

    if schema_ok and crud_ok and fk_ok:
        print("\n✓ All verifications passed! Schema is correctly applied.")
        sys.exit(0)
    else:
        print("\n✗ Some verifications failed. Please check the errors above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
