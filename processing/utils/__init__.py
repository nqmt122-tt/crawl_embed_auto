from .chunking import chunk_by_sentences, chunk_text, count_tokens
from .cleaning import clean_html, clean_for_rag
from .vietocr_utils import extract_text_vietocr
from .pdf_utils import extract_text_from_pdf

# Embedding imports are optional (requires config module)
try:
    from .embedding import generate_embeddings_batch, generate_embedding
except ImportError:
    generate_embeddings_batch = None
    generate_embedding = None

# Common helpers
def count_words(text):
    return len(text.split())

def parse_date_to_iso(date_str, source_type):
    # Simple placeholder - normally checking formats
    if not date_str: 
        return None
    return date_str

__all__ = [
    'chunk_by_sentences',
    'chunk_text',
    'count_tokens',
    'clean_html',
    'clean_for_rag',
    'generate_embeddings_batch',
    'generate_embedding',
    'extract_text_vietocr',
    'extract_text_from_pdf',
    'count_words',
    'parse_date_to_iso',
]
