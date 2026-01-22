-- Local pgvector Schema (HuggingFace)
-- Already applied to Docker container: pgvector-local

-- Enable vector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Chunks table with HuggingFace embeddings (384 dimensions for all-MiniLM-L6-v2)
-- Linked by URL
CREATE TABLE IF NOT EXISTS chunks (
  id BIGSERIAL PRIMARY KEY,
  article_url TEXT, -- References Supabase articles.url
  source_type TEXT, -- 'article' or 'pdf'
  source_path TEXT, -- Original file path
  
  chunk_index INT,
  chunk_content TEXT,
  embedding vector(384), -- all-MiniLM-L6-v2 = 384 dimensions
  
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- HNSW index for fast similarity search
CREATE INDEX IF NOT EXISTS chunks_embedding_idx 
ON chunks USING hnsw (embedding vector_cosine_ops);

-- Index for article lookups
CREATE INDEX IF NOT EXISTS idx_chunks_article_url ON chunks(article_url);
