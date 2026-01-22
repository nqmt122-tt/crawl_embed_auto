# Autonomous Content Processing System Design

## Overview

| System | Purpose | When to Run |
| :--- | :--- | :--- |
| **System A: Batch Processor** | Process existing crawled data | One-time |
| **System B: Live Scanner** | Monitor for new articles | Hourly cron |

---

## Hybrid Storage Architecture

> **Key Decision**: Split storage between cloud (Supabase) and local (pgvector) to optimize cost and capacity.

| Data Type | Location | Size Estimate |
| :--- | :--- | :--- |
| Article Metadata (URL, title, date, status) | **Supabase** (Cloud) | ~5 MB |
| Article Text Content | **Supabase** (Cloud) | ~50 MB |
| PDF Metadata | **Supabase** (Cloud) | ~2 MB |
| **Text Chunks + Embeddings** | **Local pgvector** | ~400 MB |

**Total Supabase**: ~57 MB (11% of 500 MB free tier) ✅
**Total Local**: ~400 MB (unlimited) ✅

---

## Infrastructure

### Cloud: Supabase
- **Purpose**: Store article metadata and processed text content
- **Tables**: `articles`, `article_content`
- **Setup**: Run `setup_supabase.sql` in Supabase SQL Editor

### Local: PostgreSQL + pgvector (Docker)
- **Purpose**: Store vector embeddings for semantic search
- **Tables**: `chunks` (with `vector(1536)` column)
- **Connection**: `postgresql://postgres:localdev123@localhost:5432/vectordb`

```bash
# Container is running as: pgvector-local
docker start pgvector-local  # To restart if stopped
```

---

## Data Flow

```mermaid
flowchart LR
    subgraph Input["Raw Data"]
        A[articles.json]
        B[pdfs/*.pdf]
        C[additional_ptpl/]
    end
    
    subgraph Process["Processing"]
        D[Clean HTML]
        E[Extract PDF / OCR]
        F[Chunk Text]
        G[Generate Embeddings]
    end
    
    subgraph Cloud["Supabase (Cloud)"]
        H[(articles)]
        I[(article_content)]
    end
    
    subgraph Local["Local pgvector"]
        J[(chunks + embeddings)]
    end
    
    A --> D --> F --> G --> J
    B --> E --> F
    C --> E
    D --> I
    A --> H
```

---

## Data Sources

| Source | Files | Raw Size |
| :--- | :--- | :--- |
| Camnang Articles | ~2,400 | ~50 MB |
| Camnang PDFs | ~1,500 | ~8 GB |
| additional_ptpl | ~864 | ~1.2 GB |
| **Total** | **~4,764** | **~9.3 GB** |

---

## Processing Pipeline

### Phase 1: Article Processing
1. Load `articles.json`
2. Clean HTML (remove ads, nav)
3. Save metadata to Supabase `articles`
4. Save text content to Supabase `article_content`
5. Chunk text (~500 tokens)
6. Generate embeddings (OpenAI)
7. Store chunks + vectors in local pgvector

### Phase 2: PDF Processing
1. Load PDFs from `data/pdfs/` and `additional_ptpl/`
2. Detect digital vs scanned
3. Extract text (pypdf) or OCR (tesseract)
4. Link to parent article
5. Chunk and embed
6. Store in local pgvector

---

## Configuration

| Key | Value |
| :--- | :--- |
| Chunk Size | 500 tokens |
| Chunk Overlap | 50 tokens |
| Embedding Model | `text-embedding-3-small` |
| Embedding Dimensions | 1536 |
| OCR Language | Vietnamese (`vie`) |
| Local DB Connection | `postgresql://postgres:localdev123@localhost:5432/vectordb` |
