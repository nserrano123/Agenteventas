#!/usr/bin/env python3
"""
Script to apply database migrations to Supabase.

Usage:
    python migrations/apply_migrations.py

Environment variables required:
    SUPABASE_URL: Your Supabase project URL
    SUPABASE_KEY: Your Supabase service role key (not anon key!)
"""

import os
import sys
from pathlib import Path
from supabase import create_client, Client


def get_supabase_client() -> Client:
    """Create and return a Supabase client."""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")

    if not url or not key:
        print("Error: SUPABASE_URL and SUPABASE_KEY environment variables must be set")
        print("Make sure you're using the service_role key, not the anon key!")
        sys.exit(1)

    return create_client(url, key)


def read_migration_file(filepath: Path) -> str:
    """Read and return the contents of a migration file."""
    with open(filepath, "r") as f:
        return f.read()


def apply_migration(client: Client, migration_sql: str, migration_name: str) -> bool:
    """
    Apply a migration using Supabase client.

    Note: Supabase Python client doesn't directly support raw SQL execution.
    This function uses the PostgREST API which has limitations.

    For production, consider using:
    1. Supabase Dashboard SQL Editor
    2. psql with connection string
    3. Supabase CLI: supabase db push
    """
    print(f"\n{'='*60}")
    print(f"Applying migration: {migration_name}")
    print(f"{'='*60}")

    # Note: The Supabase Python client doesn't have a direct SQL execution method
    # You'll need to use psql or the Supabase dashboard for complex migrations
    print("\nIMPORTANT: This script requires direct PostgreSQL access.")
    print("Please use one of these methods to apply migrations:")
    print("\n1. Supabase Dashboard SQL Editor:")
    print("   - Go to your Supabase project dashboard")
    print("   - Navigate to SQL Editor")
    print("   - Copy and paste the migration SQL")
    print("   - Execute")
    print("\n2. Using psql:")
    print(f"   psql $DATABASE_URL -f migrations/{migration_name}")
    print("\n3. Using Supabase CLI:")
    print("   supabase db push")

    return False


def main():
    """Main function to apply all migrations."""
    print("Sales Voice Agent - Database Migration Tool")
    print("=" * 60)

    # Get migrations directory
    migrations_dir = Path(__file__).parent

    # Migration files in order
    migration_files = [
        "001_create_opportunities_table.sql",
        "002_create_conversations_table.sql",
        "003_create_context_tables.sql",
    ]

    # Check if all migration files exist
    for filename in migration_files:
        filepath = migrations_dir / filename
        if not filepath.exists():
            print(f"Error: Migration file not found: {filename}")
            sys.exit(1)

    # Get Supabase client
    try:
        client = get_supabase_client()
        print(f"\n✓ Connected to Supabase")
    except Exception as e:
        print(f"\n✗ Failed to connect to Supabase: {e}")
        sys.exit(1)

    # Display migration instructions
    print("\n" + "=" * 60)
    print("MIGRATION INSTRUCTIONS")
    print("=" * 60)
    print("\nThe Supabase Python client doesn't support direct SQL execution.")
    print("Please apply migrations using one of these methods:\n")

    print("METHOD 1: Supabase Dashboard (Recommended)")
    print("-" * 60)
    print("1. Go to: https://app.supabase.com/project/_/sql")
    print("2. Copy the contents of migrations/000_combined_schema.sql")
    print("3. Paste into the SQL Editor")
    print("4. Click 'Run'\n")

    print("METHOD 2: PostgreSQL CLI")
    print("-" * 60)
    print("1. Get your database connection string from Supabase dashboard")
    print("2. Run: psql 'your-connection-string' -f migrations/000_combined_schema.sql\n")

    print("METHOD 3: Supabase CLI")
    print("-" * 60)
    print("1. Install: npm install -g supabase")
    print("2. Link project: supabase link --project-ref your-project-ref")
    print("3. Apply: supabase db push\n")

    print("=" * 60)
    print("\nMigration files ready:")
    for filename in migration_files:
        filepath = migrations_dir / filename
        size = filepath.stat().st_size
        print(f"  ✓ {filename} ({size} bytes)")

    print(f"\n  ✓ 000_combined_schema.sql (combined)")
    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
