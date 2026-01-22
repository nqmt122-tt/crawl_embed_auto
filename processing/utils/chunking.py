"""
Text chunking utilities using tiktoken.
"""

import tiktoken


def get_tokenizer(model: str = "text-embedding-3-small"):
    """Get the tiktoken tokenizer for the given model."""
    try:
        return tiktoken.encoding_for_model(model)
    except KeyError:
        # Fallback to cl100k_base (used by OpenAI embedding models)
        return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str, tokenizer=None) -> int:
    """Count tokens in text."""
    if tokenizer is None:
        tokenizer = get_tokenizer()
    return len(tokenizer.encode(text))


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50, tokenizer=None) -> list[str]:
    """
    Split text into chunks of approximately chunk_size tokens with overlap.
    
    Args:
        text: The text to chunk
        chunk_size: Target size of each chunk in tokens
        overlap: Number of overlapping tokens between chunks
        tokenizer: Optional pre-initialized tokenizer
    
    Returns:
        List of text chunks
    """
    if not text:
        return []
    
    if tokenizer is None:
        tokenizer = get_tokenizer()
    
    # Encode the full text
    tokens = tokenizer.encode(text)
    
    if len(tokens) <= chunk_size:
        return [text]
    
    chunks = []
    start = 0
    
    while start < len(tokens):
        # Get chunk of tokens
        end = start + chunk_size
        chunk_tokens = tokens[start:end]
        
        # Decode back to text
        chunk_text = tokenizer.decode(chunk_tokens)
        chunks.append(chunk_text)
        
        # Move start position (with overlap)
        start = end - overlap
        
        # Avoid infinite loop on edge cases
        if start >= len(tokens):
            break
    
    return chunks


def chunk_by_sentences(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """
    Split text into chunks, trying to break at sentence boundaries.
    This produces more semantically coherent chunks.
    """
    import re
    
    if not text:
        return []
    
    tokenizer = get_tokenizer()
    
    # Split into sentences
    sentences = re.split(r'(?<=[.!?])\s+', text)
    
    chunks = []
    current_chunk = []
    current_tokens = 0
    
    for sentence in sentences:
        sentence_tokens = count_tokens(sentence, tokenizer)
        
        # If single sentence exceeds chunk size, force split it
        if sentence_tokens > chunk_size:
            # Save current chunk if any
            if current_chunk:
                chunks.append(' '.join(current_chunk))
                current_chunk = []
                current_tokens = 0
            # Force split the long sentence
            chunks.extend(chunk_text(sentence, chunk_size, overlap, tokenizer))
            continue
        
        # If adding this sentence exceeds chunk size, save current and start new
        if current_tokens + sentence_tokens > chunk_size:
            if current_chunk:
                chunks.append(' '.join(current_chunk))
                # Keep last few sentences for overlap
                overlap_sentences = []
                overlap_tokens = 0
                for s in reversed(current_chunk):
                    s_tokens = count_tokens(s, tokenizer)
                    if overlap_tokens + s_tokens <= overlap:
                        overlap_sentences.insert(0, s)
                        overlap_tokens += s_tokens
                    else:
                        break
                current_chunk = overlap_sentences
                current_tokens = overlap_tokens
        
        current_chunk.append(sentence)
        current_tokens += sentence_tokens
    
    # Don't forget the last chunk
    if current_chunk:
        chunks.append(' '.join(current_chunk))
    
    return chunks
