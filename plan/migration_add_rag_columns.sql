-- Migration: Add RAG processing columns
-- Run this in Supabase SQL Editor

-- Add content_clean column for RAG-optimized text
ALTER TABLE articles ADD COLUMN IF NOT EXISTS content_clean TEXT;

-- Add date_iso for standardized ISO 8601 dates
ALTER TABLE articles ADD COLUMN IF NOT EXISTS date_iso TIMESTAMPTZ;

-- Add processed_at timestamp
ALTER TABLE articles ADD COLUMN IF NOT EXISTS processed_at TIMESTAMPTZ;

-- Add word_count for statistics
ALTER TABLE articles ADD COLUMN IF NOT EXISTS word_count INT;
