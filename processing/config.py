"""
Configuration for processing utilities.
"""

# Embedding model
EMBEDDING_MODEL_NAME = "intfloat/multilingual-e5-large"

# VietOCR settings
VIETOCR_MODEL = "vgg_transformer"  # Options: vgg_transformer, vgg_seq2seq
VIETOCR_DEVICE = "cpu"  # or "cuda" if GPU available
