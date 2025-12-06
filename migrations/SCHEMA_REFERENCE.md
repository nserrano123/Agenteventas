# Database Schema Reference

Quick reference guide for the Sales Voice Agent database schema.

## Tables Overview

### 1. opportunities

Stores qualified sales opportunities with company information, contact details, and qualification data.

**Primary Key:** `id` (UUID)

**Key Columns:**

| Column                  | Type        | Constraints     | Description                                             |
| ----------------------- | ----------- | --------------- | ------------------------------------------------------- |
| `id`                    | UUID        | PRIMARY KEY     | Unique opportunity identifier                           |
| `source`                | TEXT        | NOT NULL, CHECK | Channel origin: 'web' or 'whatsapp'                     |
| `company_name`          | TEXT        | -               | Company name                                            |
| `country`               | TEXT        | -               | Country or city location                                |
| `contact_name`          | TEXT        | -               | Contact person name                                     |
| `contact_role`          | TEXT        | -               | Contact person role                                     |
| `contact_phone`         | TEXT        | -               | Phone number                                            |
| `contact_email`         | TEXT        | -               | Email address                                           |
| `primary_need`          | TEXT        | CHECK           | Domain: ERP, CRM, TMS, HEALTH, HR, OTHER                |
| `need_description`      | TEXT        | -               | Detailed need description                               |
| `current_software`      | TEXT        | -               | Current software being used                             |
| `pain_points`           | TEXT        | -               | Identified pain points                                  |
| `estimated_users_total` | INTEGER     | -               | Total estimated users                                   |
| `estimated_users_sales` | INTEGER     | -               | Sales team size                                         |
| `estimated_users_hr`    | INTEGER     | -               | HR team size                                            |
| `estimated_users_ops`   | INTEGER     | -               | Operations team size                                    |
| `urgency`               | TEXT        | CHECK           | Urgency level: low, medium, high                        |
| `qualification_score`   | INTEGER     | CHECK (0-100)   | Calculated qualification score                          |
| `next_step`             | TEXT        | CHECK           | Next action: demo, meeting, follow_up, not_fit, pending |
| `next_step_notes`       | TEXT        | -               | Notes about next steps                                  |
| `language_code`         | TEXT        | CHECK           | Language: es, en, pt                                    |
| `channel_metadata`      | JSONB       | -               | Additional channel-specific data                        |
| `notes`                 | TEXT        | -               | General notes                                           |
| `created_at`            | TIMESTAMPTZ | DEFAULT NOW()   | Creation timestamp                                      |
| `updated_at`            | TIMESTAMPTZ | DEFAULT NOW()   | Last update timestamp (auto-updated)                    |

**Indexes:**

- `idx_opportunities_created_at` - For time-based queries
- `idx_opportunities_source` - For filtering by channel
- `idx_opportunities_primary_need` - For filtering by domain
- `idx_opportunities_qualification_score` - For sorting by score

**Triggers:**

- `update_opportunities_updated_at` - Automatically updates `updated_at` on row modification

---

### 2. conversations

Stores conversation transcripts and metadata linked to opportunities.

**Primary Key:** `id` (UUID)  
**Foreign Key:** `opportunity_id` → `opportunities(id)` ON DELETE CASCADE

**Key Columns:**

| Column               | Type        | Constraints     | Description                                 |
| -------------------- | ----------- | --------------- | ------------------------------------------- |
| `id`                 | UUID        | PRIMARY KEY     | Unique conversation identifier              |
| `opportunity_id`     | UUID        | FOREIGN KEY     | Link to opportunity                         |
| `livekit_room_name`  | TEXT        | -               | LiveKit room identifier                     |
| `channel`            | TEXT        | NOT NULL, CHECK | Channel: web, whatsapp, pstn                |
| `language_code`      | TEXT        | CHECK           | Language: es, en, pt                        |
| `transcript_text`    | TEXT        | -               | Full conversation transcript                |
| `audio_url`          | TEXT        | -               | URL to audio recording                      |
| `duration_seconds`   | INTEGER     | -               | Conversation duration                       |
| `summary`            | TEXT        | -               | AI-generated summary                        |
| `extracted_entities` | JSONB       | -               | Structured data extracted from conversation |
| `sentiment`          | TEXT        | -               | Sentiment analysis result                   |
| `metadata`           | JSONB       | -               | Additional metadata                         |
| `created_at`         | TIMESTAMPTZ | DEFAULT NOW()   | Creation timestamp                          |

**Indexes:**

- `idx_conversations_opportunity_id` - For joining with opportunities
- `idx_conversations_created_at` - For time-based queries

---

### 3. context_documents

Stores metadata for uploaded context documents used by the agent.

**Primary Key:** `id` (UUID)

**Key Columns:**

| Column        | Type        | Constraints       | Description                          |
| ------------- | ----------- | ----------------- | ------------------------------------ |
| `id`          | UUID        | PRIMARY KEY       | Unique document identifier           |
| `title`       | TEXT        | NOT NULL          | Document title                       |
| `description` | TEXT        | -                 | Document description                 |
| `category`    | TEXT        | DEFAULT 'general' | Document category                    |
| `filename`    | TEXT        | NOT NULL          | Original filename                    |
| `file_size`   | INTEGER     | -                 | File size in bytes                   |
| `file_type`   | TEXT        | -                 | File type (PDF, DOCX, etc.)          |
| `uploaded_by` | UUID        | -                 | User who uploaded the document       |
| `status`      | TEXT        | CHECK             | Status: active, archived, deleted    |
| `version`     | INTEGER     | DEFAULT 1         | Version number                       |
| `created_at`  | TIMESTAMPTZ | DEFAULT NOW()     | Creation timestamp                   |
| `updated_at`  | TIMESTAMPTZ | DEFAULT NOW()     | Last update timestamp (auto-updated) |

**Indexes:**

- `idx_context_documents_category` - For filtering by category
- `idx_context_documents_status` - For filtering by status

**Triggers:**

- `update_context_documents_updated_at` - Automatically updates `updated_at` on row modification

---

### 4. context_embeddings

Stores vector embeddings for semantic search using pgvector.

**Primary Key:** `id` (UUID)  
**Foreign Key:** `document_id` → `context_documents(id)` ON DELETE CASCADE

**Key Columns:**

| Column         | Type         | Constraints   | Description                      |
| -------------- | ------------ | ------------- | -------------------------------- |
| `id`           | UUID         | PRIMARY KEY   | Unique embedding identifier      |
| `document_id`  | UUID         | FOREIGN KEY   | Link to source document          |
| `chunk_index`  | INTEGER      | -             | Position in original document    |
| `total_chunks` | INTEGER      | -             | Total number of chunks           |
| `content`      | TEXT         | NOT NULL      | Text chunk content               |
| `embedding`    | vector(1536) | -             | 1536-dimensional vector (OpenAI) |
| `metadata`     | JSONB        | -             | Additional metadata              |
| `created_at`   | TIMESTAMPTZ  | DEFAULT NOW() | Creation timestamp               |

**Indexes:**

- `idx_context_embeddings_document_id` - For joining with documents
- `idx_context_embeddings_vector` - HNSW index for fast vector similarity search

**Vector Search:**
Uses cosine distance for semantic similarity matching.

---

## Relationships

```
opportunities (1) ←→ (N) conversations
    ↓
    Cascade delete: Deleting an opportunity deletes all its conversations

context_documents (1) ←→ (N) context_embeddings
    ↓
    Cascade delete: Deleting a document deletes all its embeddings
```

---

## Row Level Security (RLS)

All tables have RLS enabled with policies granting full access to the `service_role`.

To add user-level access control, create additional policies:

```sql
-- Example: Allow authenticated users to read opportunities
CREATE POLICY "Authenticated users can read opportunities"
    ON opportunities FOR SELECT
    TO authenticated
    USING (true);
```

---

## Common Queries

### Get opportunity with conversations

```sql
SELECT
    o.*,
    json_agg(c.*) as conversations
FROM opportunities o
LEFT JOIN conversations c ON c.opportunity_id = o.id
WHERE o.id = 'your-opportunity-id'
GROUP BY o.id;
```

### Search context by semantic similarity

```sql
SELECT
    ce.content,
    ce.metadata,
    cd.title as document_title,
    1 - (ce.embedding <=> '[your-query-embedding]'::vector) as similarity
FROM context_embeddings ce
JOIN context_documents cd ON cd.id = ce.document_id
WHERE cd.status = 'active'
ORDER BY ce.embedding <=> '[your-query-embedding]'::vector
LIMIT 5;
```

### Get top opportunities by score

```sql
SELECT
    company_name,
    qualification_score,
    primary_need,
    created_at
FROM opportunities
WHERE qualification_score IS NOT NULL
ORDER BY qualification_score DESC
LIMIT 10;
```

### Get conversation statistics

```sql
SELECT
    channel,
    language_code,
    COUNT(*) as total_conversations,
    AVG(duration_seconds) as avg_duration,
    COUNT(DISTINCT opportunity_id) as unique_opportunities
FROM conversations
GROUP BY channel, language_code;
```

---

## Data Types Reference

- **UUID**: Universally unique identifier (128-bit)
- **TEXT**: Variable-length character string
- **INTEGER**: 4-byte integer
- **TIMESTAMPTZ**: Timestamp with timezone
- **JSONB**: Binary JSON (more efficient than JSON)
- **vector(1536)**: pgvector type for embeddings

---

## Extensions Required

- **pgvector**: For vector similarity search
  ```sql
  CREATE EXTENSION IF NOT EXISTS vector;
  ```

---

## Maintenance

### Update statistics

```sql
ANALYZE opportunities;
ANALYZE conversations;
ANALYZE context_documents;
ANALYZE context_embeddings;
```

### Vacuum tables

```sql
VACUUM ANALYZE opportunities;
VACUUM ANALYZE conversations;
VACUUM ANALYZE context_documents;
VACUUM ANALYZE context_embeddings;
```

### Check table sizes

```sql
SELECT
    schemaname,
    tablename,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
```
