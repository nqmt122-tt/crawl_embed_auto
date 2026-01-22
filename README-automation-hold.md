# Import/Export AI Assistant

An intelligent AI agent that provides expert guidance on Vietnamese import/export operations, customs procedures, and logistics knowledge. Powered by RAG (Retrieval-Augmented Generation) with a curated knowledge base from industry sources.

## Vision

Build an end-to-end AI assistant that helps businesses and professionals navigate the complexities of international trade in Vietnam, from customs documentation to shipping logistics.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Import/Export AI Assistant                    │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────────┐ │
│  │ Crawlers │ → │   ETL    │ → │ Vector   │ → │     RAG      │ │
│  │          │   │ Pipeline │   │ Database │   │   Chat API   │ │
│  └──────────┘   └──────────┘   └──────────┘   └──────────────┘ │
│       ↓              ↓              ↓               ↓          │
│  Web Sources    Supabase      Embeddings      AI Responses     │
└─────────────────────────────────────────────────────────────────┘
```

---

## Components

### 1. 🕷️ Web Crawlers
Automated scrapers that collect articles from Vietnamese logistics training websites.

| Source | Website | Status |
|--------|---------|--------|
| interlink | interlink.com.vn | ✅ Active |
| vinatrain | vinatrain.edu.vn | ✅ Active |
| leanh | xuatnhapkhauleanh.edu.vn | ✅ Active |
| hcar | hcar.vn | ✅ Active |
| mison | mison.edu.vn | ✅ Active |

**Location:** `crawlers/`

---

### 2. 🔄 ETL Pipeline
Extract, Transform, Load process for data quality and preparation.

| Stage | Description | Status |
|-------|-------------|--------|
| Extract | Pull from crawled sources | ✅ Done |
| Transform | Clean HTML, standardize dates, remove ads | 🔲 TODO |
| Load | Upload to Supabase / Vector DB | ✅ Done |

**Location:** `db/`  
**Cleaning Plan:** [data_cleaning_todo.md](data_cleaning_todo.md)

---

### 3. 🧠 RAG System (Planned)
Retrieval-Augmented Generation for intelligent Q&A.

| Component | Technology | Status |
|-----------|------------|--------|
| Embeddings | OpenAI / Gemini | 🔲 TODO |
| Vector Store | Supabase pgvector / Pinecone | 🔲 TODO |
| LLM | GPT-4 / Gemini Pro | 🔲 TODO |
| Chat Interface | Streamlit / Web API | 🔲 TODO |

---

### 4. 🐳 Containerization (Planned)
Docker-based automation for scheduled crawling and deployment.

| Service | Purpose | Status |
|---------|---------|--------|
| Crawler Service | Scheduled article collection | 🔲 TODO |
| ETL Service | Data processing pipeline | 🔲 TODO |
| API Service | RAG chat endpoint | 🔲 TODO |
| Scheduler | Cron-based job orchestration | 🔲 TODO |

---

### 5. 📊 Monitoring & Analytics (Planned)
Track system health and knowledge base coverage.

| Feature | Description | Status |
|---------|-------------|--------|
| Crawl Stats | Articles per source, success rate | 🔲 TODO |
| Data Quality | Missing dates, content issues | 🔲 TODO |
| Usage Analytics | Popular queries, response quality | 🔲 TODO |

---

## Project Structure

```
├── crawlers/               # Web scraping scripts
│   ├── config.py           # Database credentials
│   ├── *_crawler.py        # Per-source crawlers
│
├── db/                     # Data storage & ETL
│   ├── content.db          # Local SQLite backup
│   ├── etl_snowflake.py    # Supabase upload script
│   └── transform_dates.py  # Date utilities
│
├── websites/               # Raw crawled data (per source)
│
├── rag/                    # (Planned) RAG components
│   ├── embeddings.py
│   ├── retriever.py
│   └── chat.py
│
├── docker/                 # (Planned) Container configs
│   ├── Dockerfile
│   └── docker-compose.yml
│
└── README.md
```

---

## Roadmap

- [x] **Phase 1: Data Collection** — Build crawlers for 5 sources
- [ ] **Phase 2: Data Cleaning** — Standardize dates, clean HTML, remove ads
- [ ] **Phase 3: RAG Setup** — Embeddings, vector store, retrieval
- [ ] **Phase 4: Chat Interface** — Streamlit or API endpoint
- [ ] **Phase 5: Automation** — Docker containers, scheduled crawling
- [ ] **Phase 6: Production** — Deploy, monitor, iterate

---

## Quick Start

```bash
# 1. Install dependencies
pip install requests beautifulsoup4 supabase

# 2. Configure credentials
# Edit crawlers/config.py with your Supabase keys

# 3. Run a crawler
cd crawlers && python interlink_crawler.py
```

---

## Use Cases

- 💬 **Q&A Bot**: "What documents do I need to import electronics to Vietnam?"
- 📋 **Procedure Lookup**: "Explain the customs clearance process for Hai Phong port"
- 📝 **Regulation Updates**: "What changed in HS code classification for 2024?"
- 🚢 **Logistics Guidance**: "Best practices for FCL vs LCL shipping"
