# Migrations Directory Index

Complete guide to database migrations for the Sales Voice Agent.

## 📁 Directory Contents

### SQL Migration Files

| File                                 | Purpose                                             | Lines | Status   |
| ------------------------------------ | --------------------------------------------------- | ----- | -------- |
| `000_combined_schema.sql`            | All migrations combined for easy deployment         | 217   | ✅ Ready |
| `001_create_opportunities_table.sql` | Creates opportunities table with indexes and RLS    | 80    | ✅ Ready |
| `002_create_conversations_table.sql` | Creates conversations table linked to opportunities | 41    | ✅ Ready |
| `003_create_context_tables.sql`      | Creates context documents and embeddings tables     | 92    | ✅ Ready |

### Python Scripts

| File                  | Purpose                                      | Lines | Executable |
| --------------------- | -------------------------------------------- | ----- | ---------- |
| `apply_migrations.py` | Helper script to guide migration application | 138   | ✅ Yes     |
| `verify_schema.py`    | Verifies schema was correctly applied        | 207   | ✅ Yes     |

### Documentation

| File                  | Purpose                                | Lines | Audience       |
| --------------------- | -------------------------------------- | ----- | -------------- |
| `QUICKSTART.md`       | 5-minute setup guide                   | 148   | 🚀 Start here! |
| `README.md`           | Detailed migration documentation       | 126   | Developers     |
| `SCHEMA_REFERENCE.md` | Complete schema reference with queries | 290   | Developers     |
| `SCHEMA_DIAGRAM.md`   | Visual diagrams and architecture       | 328   | Architects     |
| `INDEX.md`            | This file - directory overview         | -     | Everyone       |

## 🚀 Quick Start

**New to this project?** Start here:

1. Read [`QUICKSTART.md`](QUICKSTART.md) - Get your database running in 5 minutes
2. Apply migrations using `000_combined_schema.sql`
3. Verify with `python verify_schema.py`
4. Reference [`SCHEMA_REFERENCE.md`](SCHEMA_REFERENCE.md) when coding

## 📚 Documentation Guide

### For First-Time Setup

```
QUICKSTART.md → Apply migrations → verify_schema.py
```

### For Understanding the Schema

```
SCHEMA_DIAGRAM.md → SCHEMA_REFERENCE.md
```

### For Troubleshooting

```
README.md → verify_schema.py → SCHEMA_REFERENCE.md
```

## 🎯 Common Tasks

### Apply Migrations

**Easiest Method:**

1. Open Supabase Dashboard → SQL Editor
2. Copy contents of `000_combined_schema.sql`
3. Paste and run

**Alternative Methods:**

- See [`README.md`](README.md) for psql and Supabase CLI options
- Run `python apply_migrations.py` for guided instructions

### Verify Installation

```bash
uv run python migrations/verify_schema.py
```

### View Schema Details

- **Quick reference**: [`SCHEMA_REFERENCE.md`](SCHEMA_REFERENCE.md)
- **Visual diagrams**: [`SCHEMA_DIAGRAM.md`](SCHEMA_DIAGRAM.md)
- **Common queries**: [`SCHEMA_REFERENCE.md`](SCHEMA_REFERENCE.md#common-queries)

### Rollback Migrations

See [`README.md`](README.md#rollback) for rollback instructions.

## 📊 Schema Overview

### Tables Created

1. **opportunities** (80 lines)

   - Stores qualified sales opportunities
   - 20+ fields including company info, contact details, qualification data
   - 4 indexes for performance
   - RLS enabled

2. **conversations** (41 lines)

   - Stores conversation transcripts
   - Links to opportunities (1:N relationship)
   - 2 indexes for performance
   - RLS enabled

3. **context_documents** (92 lines)

   - Stores uploaded document metadata
   - Supports versioning and status tracking
   - 2 indexes for performance
   - RLS enabled

4. **context_embeddings** (92 lines)
   - Stores vector embeddings for semantic search
   - Uses pgvector extension
   - HNSW index for fast similarity search
   - Links to context_documents (1:N relationship)
   - RLS enabled

### Key Features

- ✅ **UUID Primary Keys** - Globally unique identifiers
- ✅ **Timestamps** - Auto-managed created_at and updated_at
- ✅ **Foreign Keys** - With CASCADE delete for data integrity
- ✅ **Check Constraints** - Enforce valid enum values
- ✅ **JSONB Fields** - Flexible metadata storage
- ✅ **Vector Search** - pgvector with HNSW indexing
- ✅ **RLS Policies** - Row-level security enabled
- ✅ **Performance Indexes** - Optimized for common queries

## 🔧 Requirements

### Database

- PostgreSQL 14+ (Supabase uses PostgreSQL 15)
- pgvector extension (automatically enabled in migrations)

### Python (for scripts)

- Python 3.11+
- supabase-py library
- Environment variables: `SUPABASE_URL`, `SUPABASE_KEY`

## 📖 Related Documentation

- [Design Document](../.kiro/specs/sales-voice-agent/design.md) - Full system design
- [Requirements](../.kiro/specs/sales-voice-agent/requirements.md) - Feature requirements
- [Tasks](../.kiro/specs/sales-voice-agent/tasks.md) - Implementation plan
- [Main README](../README.md) - Project overview

## 🆘 Getting Help

### Common Issues

| Issue                             | Solution                              |
| --------------------------------- | ------------------------------------- |
| "extension vector does not exist" | Enable pgvector in Supabase dashboard |
| "permission denied"               | Use service_role key, not anon key    |
| "relation already exists"         | Tables already created, you're good!  |
| Connection timeout                | Check if Supabase project is paused   |

### Resources

- 📚 [Supabase Documentation](https://supabase.com/docs)
- 📚 [pgvector Documentation](https://github.com/pgvector/pgvector)
- 📚 [PostgreSQL Documentation](https://www.postgresql.org/docs/)

## ✅ Verification Checklist

After applying migrations, verify:

- [ ] All 4 tables exist
- [ ] pgvector extension is enabled
- [ ] Indexes are created
- [ ] RLS policies are active
- [ ] Foreign key relationships work
- [ ] Triggers update timestamps
- [ ] Can insert/update/delete records
- [ ] Vector search index is functional

Run `python verify_schema.py` to check all of these automatically!

## 📝 Notes

- Migration files use `IF NOT EXISTS` for idempotency
- All tables use `gen_random_uuid()` for UUID generation (PostgreSQL 13+ built-in)
- Timestamps use `TIMESTAMPTZ` for timezone awareness
- JSONB is used instead of JSON for better performance
- Vector embeddings are 1536 dimensions (OpenAI standard)
- HNSW index provides approximate nearest neighbor search

## 🔄 Version History

| Version | Date | Changes                 |
| ------- | ---- | ----------------------- |
| 1.0     | 2024 | Initial schema creation |

---

**Ready to get started?** → [`QUICKSTART.md`](QUICKSTART.md)
