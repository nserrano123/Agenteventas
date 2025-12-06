# Database Setup Quick Start

Get your Supabase database up and running in 5 minutes.

## Prerequisites

- A Supabase account (sign up at https://supabase.com)
- Your Supabase project created

## Step 1: Get Your Credentials

1. Go to your Supabase project dashboard
2. Click on "Settings" → "API"
3. Copy these values:
   - **Project URL** (looks like: `https://xxxxx.supabase.co`)
   - **service_role key** (⚠️ NOT the anon key!)

## Step 2: Configure Environment

Add to your `.env.local` file:

```bash
SUPABASE_URL=https://xxxxx.supabase.co
SUPABASE_KEY=your-service-role-key-here
```

⚠️ **Important**: Use the `service_role` key, not the `anon` key. The service role key has full database access needed for migrations.

## Step 3: Apply Database Schema

### Option A: Supabase Dashboard (Easiest)

1. Go to your Supabase dashboard
2. Click "SQL Editor" in the left sidebar
3. Click "New query"
4. Copy the entire contents of `migrations/000_combined_schema.sql`
5. Paste into the SQL editor
6. Click "Run" (or press Cmd/Ctrl + Enter)
7. You should see "Success. No rows returned"

### Option B: Command Line

If you have `psql` installed:

```bash
# Get your connection string from Supabase dashboard (Settings → Database)
psql 'postgresql://postgres:[YOUR-PASSWORD]@db.xxxxx.supabase.co:5432/postgres' \
  -f migrations/000_combined_schema.sql
```

### Option C: Supabase CLI

```bash
# Install Supabase CLI
npm install -g supabase

# Link to your project
supabase link --project-ref your-project-ref

# Push migrations
supabase db push
```

## Step 4: Verify Installation

Run the verification script:

```bash
uv run python migrations/verify_schema.py
```

You should see:

```
✓ Connected to Supabase
✓ Table 'opportunities' exists
✓ Table 'conversations' exists
✓ Table 'context_documents' exists
✓ Table 'context_embeddings' exists
✓ All verifications passed!
```

## Step 5: Test the Connection

Try a simple query in the Supabase SQL Editor:

```sql
SELECT COUNT(*) FROM opportunities;
```

Should return `0` (no rows yet).

## What Was Created?

Your database now has:

- ✅ **opportunities** table - Stores qualified sales leads
- ✅ **conversations** table - Stores conversation transcripts
- ✅ **context_documents** table - Stores uploaded documents
- ✅ **context_embeddings** table - Stores vector embeddings for semantic search
- ✅ **Indexes** - For fast queries
- ✅ **RLS Policies** - Row-level security enabled
- ✅ **pgvector extension** - For AI-powered semantic search

## Troubleshooting

### Error: "extension vector does not exist"

The pgvector extension might not be enabled. In Supabase dashboard:

1. Go to "Database" → "Extensions"
2. Search for "vector"
3. Enable it
4. Re-run the migration

### Error: "permission denied"

You're probably using the `anon` key instead of the `service_role` key. Double-check your `SUPABASE_KEY` in `.env.local`.

### Error: "relation already exists"

The tables are already created. You can either:

- Skip this step (you're good to go!)
- Drop all tables and re-run (see migrations/README.md for rollback instructions)

### Connection timeout

Check that:

- Your Supabase project is not paused (free tier pauses after inactivity)
- Your internet connection is working
- The SUPABASE_URL is correct

## Next Steps

Now that your database is set up:

1. ✅ Continue with task 3: "Implement Supabase client and data models"
2. ✅ Start building your agent features
3. ✅ Test with real data

## Need Help?

- 📚 [Supabase Documentation](https://supabase.com/docs)
- 📚 [pgvector Documentation](https://github.com/pgvector/pgvector)
- 📚 [Project Design Document](.kiro/specs/sales-voice-agent/design.md)
- 📚 [Schema Reference](migrations/SCHEMA_REFERENCE.md)
