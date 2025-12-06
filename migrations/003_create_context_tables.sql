-- Migration: Create context management tables
-- Requirements: 21.2, 21.3

-- Enable pgvector extension for vector similarity search
CREATE EXTENSION IF NOT EXISTS vector;

-- Context documents table (for admin panel)
CREATE TABLE IF NOT EXISTS context_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- Document metadata
    title TEXT NOT NULL,
    description TEXT,
    category TEXT DEFAULT 'general',
    filename TEXT NOT NULL,
    file_size INTEGER,
    file_type TEXT,

    -- Upload information
    uploaded_by UUID,

    -- Status
    status TEXT DEFAULT 'active' CHECK (status IN ('active', 'archived', 'deleted')),

    -- Version control
    version INTEGER DEFAULT 1
);

-- Context embeddings table (for vector search)
-- This uses pgvector extension for semantic search
CREATE TABLE IF NOT EXISTS context_embeddings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ DEFAULT NOW(),

    -- Reference to source document
    document_id UUID REFERENCES context_documents(id) ON DELETE CASCADE,

    -- Chunk information
    chunk_index INTEGER,
    total_chunks INTEGER,
    content TEXT NOT NULL,

    -- Vector embedding (1536 dimensions for OpenAI embeddings)
    embedding vector(1536),

    -- Metadata
    metadata JSONB
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_context_documents_category ON context_documents(category);
CREATE INDEX IF NOT EXISTS idx_context_documents_status ON context_documents(status);
CREATE INDEX IF NOT EXISTS idx_context_embeddings_document_id ON context_embeddings(document_id);

-- Vector similarity search index (HNSW for fast approximate nearest neighbor search)
CREATE INDEX IF NOT EXISTS idx_context_embeddings_vector ON context_embeddings
USING hnsw (embedding vector_cosine_ops);

-- RLS Policies
ALTER TABLE context_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_embeddings ENABLE ROW LEVEL SECURITY;

-- Allow service role full access to context documents
CREATE POLICY "Service role has full access to context_documents"
    ON context_documents FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- Allow service role full access to context embeddings
CREATE POLICY "Service role has full access to context_embeddings"
    ON context_embeddings FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- Function to automatically update updated_at timestamp
CREATE OR REPLACE FUNCTION update_context_documents_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to update updated_at on row modification
CREATE TRIGGER update_context_documents_updated_at
    BEFORE UPDATE ON context_documents
    FOR EACH ROW
    EXECUTE FUNCTION update_context_documents_updated_at();
