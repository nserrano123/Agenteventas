-- Migration: Create vector similarity search function
-- This function enables semantic search over context embeddings using pgvector

-- Create function for matching context embeddings by similarity
CREATE OR REPLACE FUNCTION match_context_embeddings(
    query_embedding vector(1536),
    match_count int DEFAULT 3,
    filter jsonb DEFAULT '{}'::jsonb
)
RETURNS TABLE (
    id uuid,
    document_id uuid,
    content text,
    metadata jsonb,
    distance float
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        ce.id,
        ce.document_id,
        ce.content,
        ce.metadata,
        (ce.embedding <=> query_embedding) as distance
    FROM context_embeddings ce
    WHERE 
        -- Apply metadata filters if provided
        CASE 
            WHEN filter = '{}'::jsonb THEN true
            ELSE ce.metadata @> filter
        END
    ORDER BY ce.embedding <=> query_embedding
    LIMIT match_count;
END;
$$;

-- Grant execute permission to authenticated users
GRANT EXECUTE ON FUNCTION match_context_embeddings TO authenticated;
GRANT EXECUTE ON FUNCTION match_context_embeddings TO service_role;

-- Add comment
COMMENT ON FUNCTION match_context_embeddings IS 
'Performs semantic search over context embeddings using cosine distance. 
Returns the top match_count most similar chunks to the query_embedding.
Optional filter parameter allows filtering by metadata fields.';
