# Database Migrations

This directory contains SQL migration files for the Sales Voice Agent Supabase database schema.

## Migration Files

1. **001_create_opportunities_table.sql** - Creates the opportunities table with all required fields, indexes, and RLS policies
2. **002_create_conversations_table.sql** - Creates the conversations table linked to opportunities
3. **003_create_context_tables.sql** - Creates context_documents and context_embeddings tables with pgvector support

## Applying Migrations

### Option 1: Using Supabase Dashboard (Recommended for Development)

1. Log in to your Supabase project dashboard
2. Navigate to the SQL Editor
3. Copy and paste the contents of each migration file in order (001, 002, 003)
4. Execute each migration

### Option 2: Using Supabase CLI

```bash
# Install Supabase CLI if not already installed
npm install -g supabase

# Link to your project
supabase link --project-ref your-project-ref

# Apply migrations
supabase db push

# Or apply individual migrations
psql $DATABASE_URL -f migrations/001_create_opportunities_table.sql
psql $DATABASE_URL -f migrations/002_create_conversations_table.sql
psql $DATABASE_URL -f migrations/003_create_context_tables.sql
```

### Option 3: Using Combined Migration

For convenience, you can use the combined migration file:

```bash
psql $DATABASE_URL -f migrations/000_combined_schema.sql
```

## Prerequisites

- PostgreSQL 14+ (Supabase uses PostgreSQL 15)
- pgvector extension (automatically enabled in migration 003)

## Schema Overview

### opportunities

Stores qualified sales opportunities with company information, contact details, need classification, and qualification scores.

**Key Fields:**

- `source`: Channel origin (web, whatsapp)
- `primary_need`: Classified domain (ERP, CRM, TMS, HEALTH, HR, OTHER)
- `qualification_score`: 0-100 score based on collected data
- `language_code`: Detected language (es, en, pt)

### conversations

Stores conversation transcripts and metadata linked to opportunities.

**Key Fields:**

- `opportunity_id`: Foreign key to opportunities table
- `transcript_text`: Full conversation transcript
- `extracted_entities`: JSONB field for structured data extraction
- `channel`: Communication channel (web, whatsapp, pstn)

### context_documents

Stores metadata for uploaded context documents used by the agent.

**Key Fields:**

- `title`, `description`, `category`: Document metadata
- `status`: Document lifecycle (active, archived, deleted)
- `version`: Version control for document updates

### context_embeddings

Stores vector embeddings for semantic search using pgvector.

**Key Fields:**

- `document_id`: Foreign key to context_documents
- `embedding`: 1536-dimensional vector (OpenAI embeddings)
- `content`: Text chunk content
- `chunk_index`: Position in original document

## Indexes

Performance indexes are created for:

- Timestamp-based queries (created_at DESC)
- Filtering by source, need domain, qualification score
- Foreign key relationships
- Vector similarity search (HNSW index)

## Row Level Security (RLS)

All tables have RLS enabled with policies granting full access to the service role. Additional policies can be added for user-level access control.

## Rollback

To rollback migrations, drop tables in reverse order:

```sql
DROP TABLE IF EXISTS context_embeddings CASCADE;
DROP TABLE IF EXISTS context_documents CASCADE;
DROP TABLE IF EXISTS conversations CASCADE;
DROP TABLE IF EXISTS opportunities CASCADE;
DROP EXTENSION IF EXISTS vector;
```

## Notes

- The `gen_random_uuid()` function is used instead of `uuid_generate_v4()` (PostgreSQL 13+ built-in)
- Triggers automatically update `updated_at` timestamps on modifications
- Foreign key constraints use `ON DELETE CASCADE` for automatic cleanup
- Vector similarity search uses cosine distance for semantic matching
