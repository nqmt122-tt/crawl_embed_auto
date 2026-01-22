# Database Setup Plan (Phase 2)

Focus: Set up PostgreSQL + pgvector for Vietnamese Customs RAG system.

---

## Prerequisites

- [ ] PostgreSQL 15+ installed locally
- [ ] pgvector extension available
- [ ] Python packages: `psycopg2`, `sentence-transformers`

---

## Step 1: Database & Extension Setup

```sql
-- Connect to PostgreSQL and create database
CREATE DATABASE customs_rag;
\c customs_rag

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;
```

---

## Step 2: Create Tables

### 2.1 PTPL Rulings Table
```sql
CREATE TABLE ptpl_rulings (
    id SERIAL PRIMARY KEY,
    hs_code VARCHAR(12),
    product_declared TEXT,
    analysis_result TEXT,
    full_text TEXT,
    issuing_date DATE,
    issuing_unit VARCHAR(200),
    company VARCHAR(300),
    source_file VARCHAR(255),
    embedding vector(1024),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_ptpl_hs_code ON ptpl_rulings(hs_code);
CREATE INDEX idx_ptpl_date ON ptpl_rulings(issuing_date);
```

### 2.2 HS Dictionary Table
```sql
CREATE TABLE hs_dictionary (
    id SERIAL PRIMARY KEY,
    part_number VARCHAR(10),
    chapter_number VARCHAR(10),
    section_title TEXT,
    content TEXT,
    parent_context TEXT,
    source_file VARCHAR(255),
    embedding vector(1024),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_hs_chapter ON hs_dictionary(chapter_number);
```

### 2.3 Logistics Articles Table
```sql
CREATE TABLE logistics_articles (
    id SERIAL PRIMARY KEY,
    title TEXT,
    content_clean TEXT,
    article_date DATE,
    source_site VARCHAR(50),
    source_url VARCHAR(500),
    embedding vector(1024),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_articles_source ON logistics_articles(source_site);
CREATE INDEX idx_articles_date ON logistics_articles(article_date);
```

### 2.4 Announcements Table
```sql
CREATE TABLE announcements (
    id SERIAL PRIMARY KEY,
    title TEXT,
    content TEXT,
    article_date DATE,
    source_url VARCHAR(500),
    embedding vector(1024),
    created_at TIMESTAMP DEFAULT NOW()
);
```

---

## Step 3: Create Vector Search Index

```sql
-- Use IVFFlat for approximate nearest neighbor search
CREATE INDEX idx_ptpl_embedding ON ptpl_rulings 
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

CREATE INDEX idx_hs_embedding ON hs_dictionary 
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 50);

CREATE INDEX idx_articles_embedding ON logistics_articles 
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 50);

CREATE INDEX idx_announce_embedding ON announcements 
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 50);
```

---

## Step 4: Choose Embedding Model

| Model | Dimensions | Vietnamese Support | Speed |
|-------|------------|-------------------|-------|
| `intfloat/multilingual-e5-large` | 1024 | ✅ Good | Medium |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | 384 | ✅ OK | Fast |
| `VoVanPhuc/sup-SimCSE-VietNamese-phobert-base` | 768 | ✅ Best | Medium |

**Recommendation:** Start with `multilingual-e5-large` for best quality.

---

## Step 5: Create Embedding Script

File: `scripts/embed_and_store.py`

```python
# Core functions needed:
# 1. load_embedding_model()
# 2. generate_embedding(text) -> vector
# 3. insert_ptpl_with_embedding(ruling)
# 4. insert_hs_chunk_with_embedding(chunk)
# 5. insert_article_with_embedding(article)
# 6. batch_process_all_sources()
```

---

## Step 6: Search Functions

```sql
-- Example: Find similar PTPL rulings
CREATE OR REPLACE FUNCTION search_ptpl(query_embedding vector(1024), limit_n int)
RETURNS TABLE(id int, hs_code varchar, product_declared text, similarity float)
AS $$
    SELECT id, hs_code, product_declared, 
           1 - (embedding <=> query_embedding) as similarity
    FROM ptpl_rulings
    ORDER BY embedding <=> query_embedding
    LIMIT limit_n;
$$ LANGUAGE sql;
```

---

## Execution Checklist

- [ ] **Step 1:** Create database and enable pgvector
- [ ] **Step 2:** Run CREATE TABLE statements
- [ ] **Step 3:** Create IVFFlat indexes (after data loaded)
- [ ] **Step 4:** Install embedding model
- [ ] **Step 5:** Create `embed_and_store.py` script
- [ ] **Step 6:** Run data ingestion for each source:
  - [ ] PTPL rulings (~4,300 docs)
  - [ ] HS Dictionary (~9 volumes → chunks)
  - [ ] Logistics articles
  - [ ] Announcements
- [ ] **Step 7:** Verify with test queries

---

## Connection Config

```python
# scripts/config.py
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "customs_rag",
    "user": "your_user",
    "password": "your_password"
}
```

---

## Estimated Time

| Task | Time |
|------|------|
| Database setup | 15 min |
| Create tables | 10 min |
| Write embedding script | 1 hour |
| Ingest PTPL (~4300 docs) | 2-3 hours |
| Ingest HS Dictionary | 30 min |
| Ingest Articles | 30 min |
| **Total** | **~5 hours** |
