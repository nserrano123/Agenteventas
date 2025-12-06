-- Combined Database Schema for Sales Voice Agent
-- This file combines all migrations for easy deployment
-- Requirements: 13.1, 13.4, 13.5, 14.1, 14.3, 21.2, 21.3

-- ============================================================================
-- MIGRATION 001: Create opportunities table
-- ============================================================================

-- Opportunities table
CREATE TABLE IF NOT EXISTS opportunities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- Source information
    source TEXT NOT NULL CHECK (source IN ('web', 'whatsapp')),
    channel_metadata JSONB,

    -- Company information
    company_name TEXT,
    country TEXT,

    -- Contact information
    contact_name TEXT,
    contact_role TEXT,
    contact_phone TEXT,
    contact_email TEXT,

    -- Need classification
    primary_need TEXT CHECK (primary_need IN ('ERP', 'CRM', 'TMS', 'HEALTH', 'HR', 'OTHER')),
    need_description TEXT,

    -- Current state
    current_software TEXT,
    pain_points TEXT,

    -- Sizing
    estimated_users_total INTEGER,
    estimated_users_sales INTEGER,
    estimated_users_hr INTEGER,
    estimated_users_ops INTEGER,

    -- Qualification
    urgency TEXT CHECK (urgency IN ('low', 'medium', 'high')),
    qualification_score INTEGER CHECK (qualification_score >= 0 AND qualification_score <= 100),

    -- Next steps
    next_step TEXT CHECK (next_step IN ('demo', 'meeting', 'follow_up', 'not_fit', 'pending')),
    next_step_notes TEXT,

    -- Additional context
    notes TEXT,
    language_code TEXT CHECK (language_code IN ('es', 'en', 'pt'))
);

-- Indexes for opportunities
CREATE INDEX IF NOT EXISTS idx_opportunities_created_at ON opportunities(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_opportunities_source ON opportunities(source);
CREATE INDEX IF NOT EXISTS idx_opportunities_primary_need ON opportunities(primary_need);
CREATE INDEX IF NOT EXISTS idx_opportunities_qualification_score ON opportunities(qualification_score DESC);

-- RLS for opportunities
ALTER TABLE opportunities ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Service role has full access to opportunities"
    ON opportunities FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- Function to automatically update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for opportunities
CREATE TRIGGER update_opportunities_updated_at
    BEFORE UPDATE ON opportunities
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- MIGRATION 002: Create conversations table
-- ============================================================================

-- Conversations table
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    opportunity_id UUID REFERENCES opportunities(id) ON DELETE CASCADE,

    -- Session information
    livekit_room_name TEXT,
    channel TEXT NOT NULL CHECK (channel IN ('web', 'whatsapp', 'pstn')),
    language_code TEXT CHECK (language_code IN ('es', 'en', 'pt')),

    -- Conversation data
    transcript_text TEXT,
    audio_url TEXT,
    duration_seconds INTEGER,

    -- Analysis
    summary TEXT,
    extracted_entities JSONB,
    sentiment TEXT,

    -- Metadata
    metadata JSONB
);

-- Indexes for conversations
CREATE INDEX IF NOT EXISTS idx_conversations_opportunity_id ON conversations(opportunity_id);
CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON conversations(created_at DESC);

-- RLS for conversations
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Service role has full access to conversations"
    ON conversations FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- ============================================================================
-- MIGRATION 003: Create context management tables
-- ============================================================================

-- Enable pgvector extension for vector similarity search
CREATE EXTENSION IF NOT EXISTS vector;

-- Context documents table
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

-- Context embeddings table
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

-- Indexes for context tables
CREATE INDEX IF NOT EXISTS idx_context_documents_category ON context_documents(category);
CREATE INDEX IF NOT EXISTS idx_context_documents_status ON context_documents(status);
CREATE INDEX IF NOT EXISTS idx_context_embeddings_document_id ON context_embeddings(document_id);

-- Vector similarity search index (HNSW for fast approximate nearest neighbor search)
CREATE INDEX IF NOT EXISTS idx_context_embeddings_vector ON context_embeddings
USING hnsw (embedding vector_cosine_ops);

-- RLS for context tables
ALTER TABLE context_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_embeddings ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Service role has full access to context_documents"
    ON context_documents FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

CREATE POLICY "Service role has full access to context_embeddings"
    ON context_embeddings FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- Function to automatically update updated_at timestamp for context_documents
CREATE OR REPLACE FUNCTION update_context_documents_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for context_documents
CREATE TRIGGER update_context_documents_updated_at
    BEFORE UPDATE ON context_documents
    FOR EACH ROW
    EXECUTE FUNCTION update_context_documents_updated_at();
