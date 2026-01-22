"""
Configuration for the processing pipeline.
Uses local HuggingFace embeddings (sentence-transformers).
"""

# =============================================================================
# Supabase (Cloud) - Metadata & Article Content
# =============================================================================
SUPABASE_URL = 'https://tkvngpsidvafiwjiekpw.supabase.co'
SUPABASE_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InRrdm5ncHNpZHZhZml3amlla3B3Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjgwOTU0MDksImV4cCI6MjA4MzY3MTQwOX0.v1MVb2xxA_sd9HO2WfUPRPYV28cxLIzF1So30UP-4YA'
SUPABASE_TABLE_ARTICLES = 'articles'
SUPABASE_TABLE_CONTENT = 'article_content'

# =============================================================================
# Local pgvector (Docker) - Chunks & Embeddings
# =============================================================================
LOCAL_DB_HOST = 'localhost'
LOCAL_DB_PORT = 5432
LOCAL_DB_NAME = 'vectordb'
LOCAL_DB_USER = 'postgres'
LOCAL_DB_PASSWORD = 'localdev123'

# Connection string for psycopg2
LOCAL_DB_URL = f'postgresql://{LOCAL_DB_USER}:{LOCAL_DB_PASSWORD}@{LOCAL_DB_HOST}:{LOCAL_DB_PORT}/{LOCAL_DB_NAME}'

# =============================================================================
# Local Embeddings (HuggingFace)
# =============================================================================
# Model: all-MiniLM-L6-v2 (Fast, good quality, 384 dimensions)
# Model: paraphrase-multilingual-MiniLM-L12-v2 (Multilingual, 384 dims, better for Vietnamese)
EMBEDDING_MODEL_NAME = 'paraphrase-multilingual-MiniLM-L12-v2'
EMBEDDING_DIMENSIONS = 384

# =============================================================================
# Processing Configuration
# =============================================================================
CHUNK_SIZE = 500  # tokens
CHUNK_OVERLAP = 50  # tokens

# =============================================================================
# Data Paths
# =============================================================================
DATA_DIR = '/Volumes/Personal/Coding/3/websites/camnang/data'
ARTICLES_JSON = f'{DATA_DIR}/articles.json'
PDFS_DIR = f'{DATA_DIR}/pdfs'
ADDITIONAL_PTPL_DIR = '/Volumes/Personal/Coding/3/websites/additional_ptpl'
ADDITIONAL_DATA_DIR = '/Volumes/Personal/Coding/3/additional_data'

# =============================================================================
# VietOCR Configuration
# =============================================================================
VIETOCR_MODEL = 'vgg_transformer'  # Options: vgg_seq2seq, vgg_transformer
VIETOCR_DEVICE = 'cpu'  # or 'cuda' if available
