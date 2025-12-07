# Context Management Backend

This document describes the context management system for the Sales Voice Agent, which allows administrators to upload and manage documents that the agent can reference during conversations.

## Overview

The context management backend provides:

- **Document Processing**: Extract text from PDF, DOCX, TXT, and MD files
- **Text Chunking**: Split documents into manageable chunks with overlap
- **Embedding Generation**: Create vector embeddings using OpenAI
- **Vector Storage**: Store embeddings in Supabase with pgvector
- **Semantic Search**: Find relevant information using vector similarity

## Architecture

```
Document Upload → Text Extraction → Chunking → Embedding → Storage
                                                              ↓
User Query → Embedding → Vector Search → Ranked Results → Agent Response
```

## Database Schema

### context_documents Table

Stores metadata about uploaded documents:

```sql
CREATE TABLE context_documents (
    id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    title TEXT NOT NULL,
    description TEXT,
    category TEXT DEFAULT 'general',
    filename TEXT NOT NULL,
    file_size INTEGER,
    file_type TEXT,
    uploaded_by UUID,
    status TEXT DEFAULT 'active',
    version INTEGER DEFAULT 1
);
```

### context_embeddings Table

Stores vector embeddings for semantic search:

```sql
CREATE TABLE context_embeddings (
    id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ,
    document_id UUID REFERENCES context_documents(id),
    chunk_index INTEGER,
    total_chunks INTEGER,
    content TEXT NOT NULL,
    embedding vector(1536),  -- OpenAI embeddings
    metadata JSONB
);
```

## Usage

### Processing Documents

```python
from context_manager import ContextDocumentProcessor

# Initialize processor
processor = ContextDocumentProcessor(
    chunk_size=1000,
    chunk_overlap=200,
    embedding_model="text-embedding-3-small"
)

# Process a document
doc_id = await processor.process_document(
    file_path="/path/to/document.pdf",
    metadata={
        "title": "Product Documentation",
        "description": "ERP module features",
        "category": "products",
        "filename": "erp_docs.pdf",
    }
)
```

### Searching Context

```python
# Search for relevant information
results = await processor.search_context(
    query="What ERP modules does Fail Fast offer?",
    top_k=3
)

for result in results:
    print(f"Content: {result['content']}")
    print(f"Source: {result['metadata']['filename']}")
    print(f"Relevance: {result['score']:.2f}")
```

### Using in Agent

The `search_knowledge_base` tool is automatically available to the agent:

```python
from tools import search_knowledge_base

# Agent can call this tool during conversations
response = await search_knowledge_base(
    ctx=run_context,
    query="Tell me about pricing for the CRM module"
)
```

## Supported File Formats

- **PDF** (.pdf): Extracted using pypdf
- **Word** (.docx): Extracted using python-docx
- **Text** (.txt): Direct read
- **Markdown** (.md): Direct read

## Configuration

### Environment Variables

```bash
# Required for embeddings
OPENAI_API_KEY=sk-...

# Required for storage
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
```

### Chunking Parameters

- **chunk_size**: Maximum characters per chunk (default: 1000)
- **chunk_overlap**: Characters to overlap between chunks (default: 200)
- **embedding_model**: OpenAI model to use (default: "text-embedding-3-small")

## Database Setup

1. Apply the context tables migration:

```bash
python migrations/apply_migrations.py migrations/003_create_context_tables.sql
```

2. Apply the vector search function migration:

```bash
python migrations/apply_migrations.py migrations/004_create_vector_search_function.sql
```

3. Verify the setup:

```bash
python migrations/verify_schema.py
```

## API Integration

The context management system integrates with the admin panel API:

### Upload Document

```http
POST /api/admin/context/upload
Content-Type: multipart/form-data

file: <document file>
title: "Product Documentation"
description: "ERP module features"
category: "products"
```

### List Documents

```http
GET /api/admin/context/documents
```

### Delete Document

```http
DELETE /api/admin/context/documents/{document_id}
```

### Update Document

```http
PUT /api/admin/context/documents/{document_id}
Content-Type: application/json

{
  "title": "Updated Title",
  "description": "Updated description"
}
```

## Performance Considerations

### Indexing

The system uses HNSW (Hierarchical Navigable Small World) indexing for fast approximate nearest neighbor search:

```sql
CREATE INDEX idx_context_embeddings_vector
ON context_embeddings
USING hnsw (embedding vector_cosine_ops);
```

### Chunking Strategy

- Larger chunks (1000+ chars) provide more context but may be less precise
- Smaller chunks (500- chars) are more precise but may lack context
- Overlap (200 chars) ensures important information isn't split

### Embedding Costs

OpenAI text-embedding-3-small pricing (as of 2024):

- $0.02 per 1M tokens
- ~750 words per 1000 tokens
- A 10-page document (~5000 words) costs ~$0.00013

## Testing

Run the context management tests:

```bash
# Unit tests (no API keys required)
uv run pytest tests/test_context_manager.py::TestContextDocumentProcessor -v

# Integration tests (requires OPENAI_API_KEY and SUPABASE_URL)
uv run pytest tests/test_context_manager.py::TestContextManagerIntegration -v
```

## Troubleshooting

### "OpenAI API key not found"

Set the OPENAI_API_KEY environment variable:

```bash
export OPENAI_API_KEY=sk-...
```

### "Supabase connection failed"

Verify your Supabase credentials:

```bash
export SUPABASE_URL=https://your-project.supabase.co
export SUPABASE_KEY=your-anon-key
```

### "Vector search function not found"

Apply the vector search function migration:

```bash
python migrations/apply_migrations.py migrations/004_create_vector_search_function.sql
```

### "Unsupported file type"

Ensure the file has one of the supported extensions: .pdf, .docx, .txt, .md

## Future Enhancements

- Support for additional file formats (HTML, RTF, etc.)
- Automatic document versioning
- Document expiration and archival
- Multi-language embedding support
- Hybrid search (keyword + semantic)
- Document summarization
- Automatic metadata extraction
