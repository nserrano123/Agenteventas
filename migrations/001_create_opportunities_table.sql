-- Migration: Create opportunities table with all required fields
-- Requirements: 13.1, 13.4, 13.5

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

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_opportunities_created_at ON opportunities(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_opportunities_source ON opportunities(source);
CREATE INDEX IF NOT EXISTS idx_opportunities_primary_need ON opportunities(primary_need);
CREATE INDEX IF NOT EXISTS idx_opportunities_qualification_score ON opportunities(qualification_score DESC);

-- RLS Policies
ALTER TABLE opportunities ENABLE ROW LEVEL SECURITY;

-- Allow service role full access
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

-- Trigger to update updated_at on row modification
CREATE TRIGGER update_opportunities_updated_at
    BEFORE UPDATE ON opportunities
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
