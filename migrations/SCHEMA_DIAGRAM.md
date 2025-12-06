# Database Schema Diagram

Visual representation of the Sales Voice Agent database schema.

## Entity Relationship Diagram

```mermaid
erDiagram
    opportunities ||--o{ conversations : "has many"
    context_documents ||--o{ context_embeddings : "has many"

    opportunities {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        text source "web|whatsapp"
        jsonb channel_metadata
        text company_name
        text country
        text contact_name
        text contact_role
        text contact_phone
        text contact_email
        text primary_need "ERP|CRM|TMS|HEALTH|HR|OTHER"
        text need_description
        text current_software
        text pain_points
        integer estimated_users_total
        integer estimated_users_sales
        integer estimated_users_hr
        integer estimated_users_ops
        text urgency "low|medium|high"
        integer qualification_score "0-100"
        text next_step "demo|meeting|follow_up|not_fit|pending"
        text next_step_notes
        text notes
        text language_code "es|en|pt"
    }

    conversations {
        uuid id PK
        timestamptz created_at
        uuid opportunity_id FK
        text livekit_room_name
        text channel "web|whatsapp|pstn"
        text language_code "es|en|pt"
        text transcript_text
        text audio_url
        integer duration_seconds
        text summary
        jsonb extracted_entities
        text sentiment
        jsonb metadata
    }

    context_documents {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        text title
        text description
        text category
        text filename
        integer file_size
        text file_type
        uuid uploaded_by
        text status "active|archived|deleted"
        integer version
    }

    context_embeddings {
        uuid id PK
        timestamptz created_at
        uuid document_id FK
        integer chunk_index
        integer total_chunks
        text content
        vector_1536 embedding
        jsonb metadata
    }
```

## Table Relationships

### opportunities → conversations (1:N)

- **Relationship**: One opportunity can have multiple conversations
- **Foreign Key**: `conversations.opportunity_id` → `opportunities.id`
- **Cascade**: Deleting an opportunity deletes all its conversations
- **Use Case**: Track all conversation attempts for a single lead

### context_documents → context_embeddings (1:N)

- **Relationship**: One document is split into multiple chunks with embeddings
- **Foreign Key**: `context_embeddings.document_id` → `context_documents.id`
- **Cascade**: Deleting a document deletes all its embeddings
- **Use Case**: Semantic search across document chunks

## Data Flow Diagram

```mermaid
flowchart TB
    subgraph "Lead Intake"
        WEB[Web Form]
        WA[WhatsApp]
    end

    subgraph "Voice Session"
        ROOM[LiveKit Room]
        AGENT[Voice Agent]
    end

    subgraph "Database"
        OPP[(opportunities)]
        CONV[(conversations)]
        CTX_DOC[(context_documents)]
        CTX_EMB[(context_embeddings)]
    end

    subgraph "Admin Panel"
        UPLOAD[Document Upload]
        SEARCH[Semantic Search]
    end

    WEB --> OPP
    WA --> OPP

    OPP --> ROOM
    ROOM --> AGENT

    AGENT --> CONV
    AGENT --> OPP

    AGENT -.query.-> CTX_EMB
    CTX_EMB -.results.-> AGENT

    UPLOAD --> CTX_DOC
    CTX_DOC --> CTX_EMB

    SEARCH -.query.-> CTX_EMB
    CTX_EMB -.results.-> SEARCH

    style OPP fill:#ff6b35
    style CONV fill:#004e89
    style CTX_DOC fill:#00d9ff
    style CTX_EMB fill:#00d9ff
```

## Index Strategy

### Performance Indexes

```mermaid
graph LR
    subgraph "opportunities"
        IDX1[idx_created_at<br/>DESC]
        IDX2[idx_source]
        IDX3[idx_primary_need]
        IDX4[idx_qualification_score<br/>DESC]
    end

    subgraph "conversations"
        IDX5[idx_opportunity_id]
        IDX6[idx_created_at<br/>DESC]
    end

    subgraph "context_documents"
        IDX7[idx_category]
        IDX8[idx_status]
    end

    subgraph "context_embeddings"
        IDX9[idx_document_id]
        IDX10[idx_vector<br/>HNSW]
    end

    style IDX1 fill:#90EE90
    style IDX2 fill:#90EE90
    style IDX3 fill:#90EE90
    style IDX4 fill:#90EE90
    style IDX5 fill:#87CEEB
    style IDX6 fill:#87CEEB
    style IDX7 fill:#FFB6C1
    style IDX8 fill:#FFB6C1
    style IDX9 fill:#DDA0DD
    style IDX10 fill:#DDA0DD
```

### Index Usage Patterns

| Query Pattern                 | Index Used                              | Performance     |
| ----------------------------- | --------------------------------------- | --------------- |
| Recent opportunities          | `idx_opportunities_created_at`          | O(log n)        |
| Filter by channel             | `idx_opportunities_source`              | O(log n)        |
| Filter by domain              | `idx_opportunities_primary_need`        | O(log n)        |
| Top qualified leads           | `idx_opportunities_qualification_score` | O(log n)        |
| Conversations for opportunity | `idx_conversations_opportunity_id`      | O(log n)        |
| Recent conversations          | `idx_conversations_created_at`          | O(log n)        |
| Documents by category         | `idx_context_documents_category`        | O(log n)        |
| Active documents              | `idx_context_documents_status`          | O(log n)        |
| Embeddings for document       | `idx_context_embeddings_document_id`    | O(log n)        |
| Semantic search               | `idx_context_embeddings_vector` (HNSW)  | O(log n) approx |

## Vector Search Architecture

```mermaid
flowchart LR
    subgraph "Document Processing"
        DOC[Document]
        CHUNK[Text Chunks]
        EMBED[Generate Embeddings]
    end

    subgraph "Storage"
        CTX_DOC[(context_documents)]
        CTX_EMB[(context_embeddings)]
    end

    subgraph "Search"
        QUERY[User Query]
        Q_EMBED[Query Embedding]
        SEARCH[Vector Search<br/>HNSW Index]
        RESULTS[Top K Results]
    end

    DOC --> CHUNK
    CHUNK --> EMBED
    EMBED --> CTX_EMB
    DOC --> CTX_DOC

    QUERY --> Q_EMBED
    Q_EMBED --> SEARCH
    CTX_EMB --> SEARCH
    SEARCH --> RESULTS

    style CTX_EMB fill:#00d9ff
    style SEARCH fill:#ff6b35
```

### Vector Search Details

- **Embedding Model**: OpenAI text-embedding-ada-002 (1536 dimensions)
- **Index Type**: HNSW (Hierarchical Navigable Small World)
- **Distance Metric**: Cosine similarity
- **Chunk Size**: 1000 characters with 200 character overlap
- **Search Performance**: ~O(log n) approximate nearest neighbor

## Data Lifecycle

```mermaid
stateDiagram-v2
    [*] --> LeadCreated: Web/WhatsApp intake
    LeadCreated --> OpportunityCreated: Create opportunity record
    OpportunityCreated --> ConversationStarted: Voice session begins
    ConversationStarted --> ConversationActive: Agent collecting data
    ConversationActive --> ConversationEnded: Session ends
    ConversationEnded --> OpportunityUpdated: Update qualification score
    OpportunityUpdated --> [*]: Ready for follow-up

    state OpportunityCreated {
        [*] --> DataCollection
        DataCollection --> Classification
        Classification --> Discovery
        Discovery --> Closing
    }

    state ConversationActive {
        [*] --> Transcribing
        Transcribing --> Analyzing
        Analyzing --> Responding
        Responding --> Transcribing
    }
```

## Storage Estimates

Approximate storage requirements per record:

| Table              | Avg Size/Record | 1K Records | 10K Records | 100K Records |
| ------------------ | --------------- | ---------- | ----------- | ------------ |
| opportunities      | ~2 KB           | 2 MB       | 20 MB       | 200 MB       |
| conversations      | ~10 KB          | 10 MB      | 100 MB      | 1 GB         |
| context_documents  | ~1 KB           | 1 MB       | 10 MB       | 100 MB       |
| context_embeddings | ~6 KB           | 6 MB       | 60 MB       | 600 MB       |

**Notes:**

- Conversation size varies with transcript length
- Embeddings are 1536 floats (4 bytes each) = ~6 KB per chunk
- JSONB fields can significantly increase size
- Indexes add ~20-30% overhead

## Security Model

```mermaid
flowchart TB
    subgraph "Access Control"
        SERVICE[Service Role<br/>Full Access]
        AUTH[Authenticated Users<br/>Limited Access]
        ANON[Anonymous<br/>No Access]
    end

    subgraph "RLS Policies"
        OPP_RLS[opportunities RLS]
        CONV_RLS[conversations RLS]
        DOC_RLS[context_documents RLS]
        EMB_RLS[context_embeddings RLS]
    end

    SERVICE --> OPP_RLS
    SERVICE --> CONV_RLS
    SERVICE --> DOC_RLS
    SERVICE --> EMB_RLS

    AUTH -.future.-> OPP_RLS
    AUTH -.future.-> CONV_RLS

    ANON -.blocked.-> OPP_RLS
    ANON -.blocked.-> CONV_RLS
    ANON -.blocked.-> DOC_RLS
    ANON -.blocked.-> EMB_RLS

    style SERVICE fill:#90EE90
    style AUTH fill:#FFD700
    style ANON fill:#FF6B6B
```

Current RLS policies grant full access to `service_role` only. Additional policies can be added for user-level access control.
