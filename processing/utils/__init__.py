from .chunking import chunk_by_sentences
from .cleaning import clean_html, clean_for_rag
from .embedding import generate_embeddings_batch, generate_embedding
from .vietocr_utils import extract_text_vietocr
from .pdf_utils import extract_text_from_pdf

# Common helpers
def count_words(text):
    return len(text.split())

def parse_date_to_iso(date_str, source_type):
    # Simple placeholder - normally checking formats
    if not date_str: 
        return None
    return date_str
