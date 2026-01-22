# Vietnamese Customs RAG System Implementation Plan

Build a Retrieval-Augmented Generation system to help users query Vietnamese customs classification data, HS code definitions, regulatory announcements, and logistics knowledge.

---

## Data Sources Overview

| Source | Description | Volume | Format |
|--------|-------------|--------|--------|
| **PTPL** (Phân tích phân loại) | Product classification rulings | ~4,300 docs | Extracted PDFs → JSON |
| **HS Dictionary** (Chú giải HS) | HS code explanations by chapter | 9 volumes | Large PDFs → JSON |
| **Pre-announcements** | Customs department bulletins | Crawled articles | HTML → cleaned text |
| **Logistics Articles** | Knowledge base from training sites | Multiple crawlers | HTML articles (interlink, vinatrain, leanh, mison, hcar) |

---

## Phase 1: Data Processing Pipeline

### 1.1 PTPL Document Processor
Extract structured metadata from classification rulings:

```
Input: /data/pdf_extracted/*.json
Output: Structured records with HS code, product name, analysis result, date
```

**Key fields to extract:**
- `hs_code` - Classification code (regex: `\d{4}\.\d{2}\.\d{2}`)
- `product_declared` - Tên mẫu khai báo
- `analysis_result` - Kết quả phân tích
- `issuing_unit` - Chi cục Kiểm định
- `date` - Ngày ban hành

---

### 1.2 HS Dictionary Processor
Chunk the large HS annotation documents by chapter/section:

```
Input: /data/extracted/chu_giai_hs/*.json
Output: Chunks with hierarchical context (Part → Chapter → Section)
```

**Chunking strategy:**
- Split by markdown headers (`## Chương XX:`, `## TỔNG QUÁT`, etc.)
- Preserve parent context in each chunk
- Target chunk size: 500-1000 tokens

---

### 1.3 Logistics Article Processor
Clean HTML and chunk educational articles from crawled websites:

```
Input: /db/content.json + Supabase tables (interlink, vinatrain, leanh, etc.)
Output: Clean text chunks with source/date metadata
```

**Cleaning pipeline (per data_cleaning_todo.md):**
1. HTML → Plain text (strip tags, normalize whitespace)
2. Remove promotional content (phone numbers, CTAs, course signup)
3. Standardize dates to ISO 8601

### 1.4 Pre-announcement Processor
Standard text chunking for customs bulletins:

```
Input: Crawled camnang announcement data
Output: Overlapping chunks with date metadata
```

**Chunking strategy:**
- Recursive text splitter
- Chunk size: 600 tokens, overlap: 100 tokens
- Preserve article date for temporal filtering

---

## Phase 2: Embedding & Storage

### 2.1 Embedding Model Selection
**Recommended:** `intfloat/multilingual-e5-large`
- Good Vietnamese language support
- 1024-dimension embeddings
- Handles technical/legal terminology

**Alternative:** `VoVanPhuc/sup-SimCSE-VietNamese-phobert-base`
- Vietnamese-specific model
- Smaller size, faster inference

---

### 2.2 Database Schema (PostgreSQL + pgvector)

```sql
-- PTPL rulings collection
CREATE TABLE ptpl_rulings (
    id SERIAL PRIMARY KEY,
    hs_code VARCHAR(12),
    product_declared TEXT,
    analysis_result TEXT,
    full_text TEXT,
    issuing_date DATE,
    issuing_unit VARCHAR(200),
    source_file VARCHAR(255),
    embedding vector(1024),
    created_at TIMESTAMP DEFAULT NOW()
);

-- Logistics knowledge articles
CREATE TABLE logistics_articles (
    id SERIAL PRIMARY KEY,
    title TEXT,
    content_clean TEXT,
    article_date DATE,
    source_site VARCHAR(50),  -- 'interlink', 'vinatrain', 'leanh', etc.
    source_url VARCHAR(500),
    embedding vector(1024),
    created_at TIMESTAMP DEFAULT NOW()
);

-- HS Dictionary chunks
CREATE TABLE hs_dictionary (
    id SERIAL PRIMARY KEY,
    part_number VARCHAR(10),
    chapter_number VARCHAR(10),
    section_title TEXT,
    content TEXT,
    parent_context TEXT,
    embedding vector(1024),
    created_at TIMESTAMP DEFAULT NOW()
);

-- Pre-announcements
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

## Phase 3: Retrieval System

### 3.1 Hybrid Search Architecture

```
┌──────────────────────────────────────────────────────────┐
│                      User Query                          │
└──────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────┐
│               Query Classification (LLM)                 │
│  → "HS lookup" / "Explain" / "Procedure" / "Knowledge"   │
└──────────────────────────────────────────────────────────┘
                            │
        ┌───────────┬───────┼───────┬───────────┐
        ▼           ▼       ▼       ▼           ▼
  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐
  │   PTPL   │ │ HS Dict  │ │Logistics │ │Announce- │
  │ rulings  │ │ chapters │ │ Articles │ │  ments   │
  └──────────┘ └──────────┘ └──────────┘ └──────────┘
        │           │           │           │
        └───────────┴───────────┴───────────┘
                            ▼
┌──────────────────────────────────────────────────────────┐
│              Hybrid: BM25 + Vector Search                │
│              (exact HS codes + semantic)                 │
└──────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────┐
│                    Re-ranker (optional)                  │
│               Cross-encoder for top-k results            │
└──────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────┐
│                   LLM Response Generation                │
└──────────────────────────────────────────────────────────┘
```

---

### 3.2 Query Routing Logic

| Query Pattern | Primary Source | Weight |
|---------------|----------------|--------|
| "Mã HS của [product]?" | PTPL | 0.7 |
| "Giải thích chương/nhóm X" | HS Dictionary | 0.8 |
| "Incoterms/Bill of Lading/logistics?" | Logistics Articles | 0.7 |
| "Quy định mới về..." | Announcements | 0.6 |
| "Thủ tục hải quan như thế nào?" | Logistics + PTPL | 0.6 |
| General classification | All sources | Equal |

---

## Phase 4: Application Layer

### 4.1 API Endpoints

```
POST /api/query
  - body: { question: string, filters?: { date_range?, hs_chapter? } }
  - returns: { answer: string, sources: Source[] }

GET /api/hs-lookup/{code}
  - returns: { definition: string, related_rulings: Ruling[] }

GET /api/search
  - query: { q: string, source?: 'ptpl'|'hs_dict'|'announcements' }
  - returns: { results: Document[] }
```

---

### 4.2 UI Components (Streamlit)

1. **Chat Interface** - Main Q&A with source citations
2. **HS Code Browser** - Hierarchical navigation of HS chapters
3. **Ruling Search** - Filter/search PTPL rulings by product, date, HS code
4. **Admin Panel** - Data ingestion status, embedding progress

---

## Implementation Checklist

### Phase 1: Data Processing
- [x] Create PTPL metadata extractor (`scripts/process_ptpl.py`)
- [x] Create HS Dictionary chapter splitter (`scripts/process_hs_dict.py`)
- [ ] Create logistics article cleaner (HTML→text, remove promos)
- [ ] Create announcement chunker
- [ ] Build unified processing pipeline script

### Phase 2: Storage
- [ ] Set up PostgreSQL with pgvector extension
- [ ] Create database schema (tables + indexes)
- [ ] Build embedding generation script
- [ ] Ingest all three data sources

### Phase 3: Retrieval
- [ ] Implement hybrid search (BM25 + vector)
- [ ] Add query classification logic
- [ ] Implement source-weighted retrieval
- [ ] Add re-ranking (optional)

### Phase 4: Application
- [ ] Build FastAPI backend
- [ ] Create Streamlit UI
- [ ] Add source citation display
- [ ] Deploy and test

---

## File Structure

```
/Volumes/Personal/Coding/3/
├── data/
│   ├── pdf_extracted/           # PTPL rulings (existing)
│   ├── extracted/chu_giai_hs/   # HS Dictionary (existing)
│   └── processed/               # Processed chunks (new)
├── db/
│   └── content.json             # Crawled logistics articles
├── crawlers/                    # Site-specific crawlers
│   ├── interlink_crawler.py
│   ├── vinatrain_crawler.py
│   ├── leanh_crawler.py
│   ├── mison_crawler.py
│   └── hcar_crawler.py
├── scripts/
│   ├── process_ptpl.py          # PTPL processor ✓
│   ├── process_hs_dict.py       # HS Dictionary processor ✓
│   ├── process_articles.py      # Logistics article cleaner
│   ├── embed_and_store.py       # Embedding pipeline
│   └── hybrid_search.py         # Retrieval logic
├── api/
│   └── main.py                  # FastAPI app
├── ui/
│   └── app.py                   # Streamlit app
└── plan/
    └── rag_implementation.md    # This plan
```

---

## Estimated Effort

| Phase | Tasks | Est. Time |
|-------|-------|-----------|
| Phase 1 | Data processing pipelines | 4-6 hours |
| Phase 2 | Embedding & storage | 2-3 hours |
| Phase 3 | Retrieval system | 4-6 hours |
| Phase 4 | Application layer | 4-6 hours |
| **Total** | | **14-21 hours** |
