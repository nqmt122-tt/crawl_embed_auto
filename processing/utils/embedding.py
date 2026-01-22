"""
Local embedding utilities using sentence-transformers.
"""

from typing import List
import sys

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    print("Installing sentence-transformers...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "sentence-transformers", "torch"])
    from sentence_transformers import SentenceTransformer

sys.path.append('/Volumes/Personal/Coding/3/processing')
from config import EMBEDDING_MODEL_NAME

# Global variable to cache the model in memory
_MODEL = None

def get_model():
    """Load or return the cached model."""
    global _MODEL
    if _MODEL is None:
        print(f"    ⏳ Loading local model: {EMBEDDING_MODEL_NAME}...")
        _MODEL = SentenceTransformer(EMBEDDING_MODEL_NAME)
        print("    ✅ Model loaded")
    return _MODEL


def generate_embedding(text: str) -> List[float]:
    """
    Generate embedding for a single text.
    """
    model = get_model()
    return model.encode(text).tolist()


def generate_embeddings_batch(texts: List[str], batch_size: int = 32) -> List[List[float]]:
    """
    Generate embeddings for a batch of texts.
    Runs locally on CPU/GPU. Fast and free.
    """
    if not texts:
        return []

    model = get_model()
    
    # SentenceTransformers handles batching internally if we pass a list
    # but we can explicitly batch if lists are huge to manage RAM
    embeddings = model.encode(texts, batch_size=batch_size, show_progress_bar=False)
    
    return embeddings.tolist()
