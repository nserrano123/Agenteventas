-- Migration: Create conversations table
-- Requirements: 14.1, 14.3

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

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_conversations_opportunity_id ON conversations(opportunity_id);
CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON conversations(created_at DESC);

-- RLS Policies
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;

-- Allow service role full access
CREATE POLICY "Service role has full access to conversations"
    ON conversations FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);
