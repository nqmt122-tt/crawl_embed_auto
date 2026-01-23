"""
HS Dictionary Processor (Chú giải HS)

Processes the HS code explanation/annotation PDFs from /data/chu_giai/
Pipeline:
1. Extract text from PDFs (digital or OCR)
2. Parse hierarchical structure (Part → Chapter → Section)
3. Chunk by chapter/section preserving context
4. Output structured JSON ready for embedding

Input: /data/chu_giai/*.pdf
Output: /data/extracted/chu_giai_hs/*.json
"""

import os
import re
import json
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional
from dataclasses import dataclass, asdict

# Add parent directory for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import utilities directly (avoid embedding module which has config dependency)
from utils.pdf_utils import extract_text_from_pdf
from utils.chunking import chunk_by_sentences, count_tokens


# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class HSChunk:
    """A chunk of HS dictionary content with hierarchical context."""
    chunk_id: str
    volume: int                    # PDF volume number (1-5)
    part_number: Optional[str]     # e.g., "I", "II"
    part_title: Optional[str]      # e.g., "ĐỘNG VẬT SỐNG VÀ SẢN PHẨM ĐỘNG VẬT"
    chapter_number: Optional[str]  # e.g., "01", "02"
    chapter_title: Optional[str]   # e.g., "Chương 1: Động vật sống"
    section_type: str              # "tong_quat", "chu_giai", "phan_nhom", "general"
    section_title: Optional[str]   # Original section header
    content: str                   # Chunk text content
    parent_context: str            # Combined context from hierarchy
    token_count: int               # Token count for chunk
    source_file: str               # Original PDF filename
    extracted_at: str              # ISO timestamp


# =============================================================================
# HEADER PATTERNS FOR PARSING
# =============================================================================

# Pattern for Part headers (e.g., "PHẦN I", "Phần II")
PART_PATTERN = re.compile(
    r'^(?:PHẦN|Phần)\s*([IVXLC]+|[0-9]+)\s*[:\.\-]?\s*(.*)$',
    re.MULTILINE | re.IGNORECASE
)

# Pattern for Chapter headers (e.g., "Chương 01:", "CHƯƠNG 1", "Chương 01")
CHAPTER_PATTERN = re.compile(
    r'^(?:CHƯƠNG|Chương)\s*(\d{1,2})\s*[:\.\-]?\s*(.*)$',
    re.MULTILINE | re.IGNORECASE
)

# Pattern for section markers
SECTION_PATTERNS = {
    'tong_quat': re.compile(r'(?:TỔNG QUÁT|Tổng quát)', re.IGNORECASE),
    'chu_giai': re.compile(r'(?:CHÚ GIẢI|Chú giải)', re.IGNORECASE),
    'phan_nhom': re.compile(r'(?:CHÚ GIẢI PHÂN NHÓM|Chú giải phân nhóm)', re.IGNORECASE),
    'noi_dung': re.compile(r'(?:NỘI DUNG|Nội dung)', re.IGNORECASE),
}

# HS code pattern for reference extraction
HS_CODE_PATTERN = re.compile(r'\b(\d{2}\.\d{2})\b|\b(\d{4}\.\d{2}\.\d{2})\b')


# =============================================================================
# EXTRACTION FUNCTIONS
# =============================================================================

def extract_volume_text(pdf_path: str) -> dict:
    """
    Extract text from an HS Dictionary PDF volume.
    
    Returns:
        dict with keys: text, char_count, word_count, ocr_method
    """
    print(f"📖 Extracting text from: {pdf_path}")
    
    text = extract_text_from_pdf(pdf_path)
    
    return {
        'text': text,
        'char_count': len(text),
        'word_count': len(text.split()),
        'source_path': pdf_path,
        'filename': os.path.basename(pdf_path),
    }


def clean_extracted_text(text: str) -> str:
    """
    Clean extracted text for better parsing.
    """
    # Normalize whitespace
    text = re.sub(r'\r\n', '\n', text)
    text = re.sub(r'\r', '\n', text)
    
    # Remove excessive blank lines
    text = re.sub(r'\n{4,}', '\n\n\n', text)
    
    # Remove page numbers and headers (common in PDFs)
    text = re.sub(r'^\s*\d+\s*$', '', text, flags=re.MULTILINE)
    
    # Fix common OCR issues
    text = text.replace('ﬁ', 'fi')
    text = text.replace('ﬂ', 'fl')
    
    # Normalize Vietnamese diacritics (common OCR errors)
    # Keep original but fix obvious issues
    
    return text.strip()


def parse_structure(text: str) -> list[dict]:
    """
    Parse the hierarchical structure from HS dictionary text.
    
    Returns list of sections with their context.
    """
    sections = []
    
    # Track current hierarchy
    current_part = {'number': None, 'title': None}
    current_chapter = {'number': None, 'title': None}
    
    # Split by major sections (chapters or parts)
    lines = text.split('\n')
    current_section = {
        'type': 'general',
        'title': None,
        'content': [],
        'part': current_part.copy(),
        'chapter': current_chapter.copy(),
    }
    
    for i, line in enumerate(lines):
        line_stripped = line.strip()
        
        # Check for Part header
        part_match = PART_PATTERN.match(line_stripped)
        if part_match:
            # Save previous section
            if current_section['content']:
                sections.append(current_section)
            
            current_part = {
                'number': part_match.group(1),
                'title': part_match.group(2).strip() if part_match.group(2) else None
            }
            current_chapter = {'number': None, 'title': None}
            
            current_section = {
                'type': 'part_header',
                'title': line_stripped,
                'content': [line],
                'part': current_part.copy(),
                'chapter': current_chapter.copy(),
            }
            continue
        
        # Check for Chapter header
        chapter_match = CHAPTER_PATTERN.match(line_stripped)
        if chapter_match:
            # Save previous section
            if current_section['content']:
                sections.append(current_section)
            
            current_chapter = {
                'number': chapter_match.group(1).zfill(2),
                'title': chapter_match.group(2).strip() if chapter_match.group(2) else None
            }
            
            current_section = {
                'type': 'chapter_header',
                'title': line_stripped,
                'content': [line],
                'part': current_part.copy(),
                'chapter': current_chapter.copy(),
            }
            continue
        
        # Check for section markers (TỔNG QUÁT, CHÚ GIẢI, etc.)
        for section_type, pattern in SECTION_PATTERNS.items():
            if pattern.search(line_stripped):
                # Save previous section
                if current_section['content']:
                    sections.append(current_section)
                
                current_section = {
                    'type': section_type,
                    'title': line_stripped,
                    'content': [line],
                    'part': current_part.copy(),
                    'chapter': current_chapter.copy(),
                }
                break
        else:
            # Regular line - add to current section
            current_section['content'].append(line)
    
    # Don't forget the last section
    if current_section['content']:
        sections.append(current_section)
    
    return sections


def build_parent_context(section: dict) -> str:
    """
    Build hierarchical context string for a section.
    """
    parts = []
    
    if section['part']['number']:
        part_str = f"Phần {section['part']['number']}"
        if section['part']['title']:
            part_str += f": {section['part']['title']}"
        parts.append(part_str)
    
    if section['chapter']['number']:
        chapter_str = f"Chương {section['chapter']['number']}"
        if section['chapter']['title']:
            chapter_str += f": {section['chapter']['title']}"
        parts.append(chapter_str)
    
    if section['title'] and section['type'] not in ['part_header', 'chapter_header']:
        parts.append(section['title'])
    
    return " > ".join(parts) if parts else "Chú giải HS"


# =============================================================================
# CHUNKING FUNCTIONS
# =============================================================================

def chunk_section(
    section: dict,
    volume: int,
    source_file: str,
    chunk_size: int = 800,
    overlap: int = 100
) -> list[HSChunk]:
    """
    Chunk a section into embedding-ready pieces.
    """
    content = '\n'.join(section['content'])
    content = clean_extracted_text(content)
    
    if not content.strip():
        return []
    
    parent_context = build_parent_context(section)
    
    # Check if content fits in one chunk
    token_count = count_tokens(content)
    
    if token_count <= chunk_size:
        # Single chunk
        chunk = HSChunk(
            chunk_id=f"vol{volume}_ch{section['chapter']['number'] or '00'}_{section['type']}_0",
            volume=volume,
            part_number=section['part']['number'],
            part_title=section['part']['title'],
            chapter_number=section['chapter']['number'],
            chapter_title=section['chapter']['title'],
            section_type=section['type'],
            section_title=section['title'],
            content=content,
            parent_context=parent_context,
            token_count=token_count,
            source_file=source_file,
            extracted_at=datetime.now().isoformat()
        )
        return [chunk]
    
    # Need to split into multiple chunks
    text_chunks = chunk_by_sentences(content, chunk_size=chunk_size, overlap=overlap)
    
    chunks = []
    for i, text in enumerate(text_chunks):
        chunk = HSChunk(
            chunk_id=f"vol{volume}_ch{section['chapter']['number'] or '00'}_{section['type']}_{i}",
            volume=volume,
            part_number=section['part']['number'],
            part_title=section['part']['title'],
            chapter_number=section['chapter']['number'],
            chapter_title=section['chapter']['title'],
            section_type=section['type'],
            section_title=section['title'],
            content=text,
            parent_context=parent_context,
            token_count=count_tokens(text),
            source_file=source_file,
            extracted_at=datetime.now().isoformat()
        )
        chunks.append(chunk)
    
    return chunks


# =============================================================================
# MAIN PROCESSING PIPELINE
# =============================================================================

def process_volume(
    pdf_path: str,
    volume_number: int,
    output_dir: str,
    chunk_size: int = 800,
    overlap: int = 100
) -> dict:
    """
    Process a single HS Dictionary PDF volume.
    
    Returns:
        dict with processing stats
    """
    print(f"\n{'='*60}")
    print(f"Processing Volume {volume_number}: {pdf_path}")
    print(f"{'='*60}")
    
    # Step 1: Extract text
    extracted = extract_volume_text(pdf_path)
    print(f"✅ Extracted {extracted['char_count']:,} chars, {extracted['word_count']:,} words")
    
    # Step 2: Clean text
    clean_text = clean_extracted_text(extracted['text'])
    
    # Step 3: Save raw text for reference
    raw_output_path = os.path.join(output_dir, f"volume_{volume_number}_raw.txt")
    with open(raw_output_path, 'w', encoding='utf-8') as f:
        f.write(clean_text)
    print(f"💾 Saved raw text to: {raw_output_path}")
    
    # Step 4: Parse structure
    sections = parse_structure(clean_text)
    print(f"📑 Found {len(sections)} sections")
    
    # Step 5: Chunk sections
    all_chunks = []
    for section in sections:
        chunks = chunk_section(
            section,
            volume=volume_number,
            source_file=extracted['filename'],
            chunk_size=chunk_size,
            overlap=overlap
        )
        all_chunks.extend(chunks)
    
    print(f"🧩 Created {len(all_chunks)} chunks")
    
    # Step 6: Save chunks as JSON
    chunks_output_path = os.path.join(output_dir, f"volume_{volume_number}_chunks.json")
    with open(chunks_output_path, 'w', encoding='utf-8') as f:
        json.dump(
            [asdict(chunk) for chunk in all_chunks],
            f,
            ensure_ascii=False,
            indent=2
        )
    print(f"💾 Saved chunks to: {chunks_output_path}")
    
    # Calculate stats
    total_tokens = sum(c.token_count for c in all_chunks)
    avg_tokens = total_tokens / len(all_chunks) if all_chunks else 0
    
    stats = {
        'volume': volume_number,
        'source_file': extracted['filename'],
        'char_count': extracted['char_count'],
        'word_count': extracted['word_count'],
        'section_count': len(sections),
        'chunk_count': len(all_chunks),
        'total_tokens': total_tokens,
        'avg_tokens_per_chunk': round(avg_tokens, 1),
        'raw_text_path': raw_output_path,
        'chunks_path': chunks_output_path,
    }
    
    return stats


def process_all_volumes(
    input_dir: str,
    output_dir: str,
    chunk_size: int = 800,
    overlap: int = 100
) -> list[dict]:
    """
    Process all HS Dictionary PDF volumes in the input directory.
    
    Args:
        input_dir: Directory containing PDF files (1.pdf, 2.pdf, etc.)
        output_dir: Directory to save extracted text and chunks
        chunk_size: Target chunk size in tokens
        overlap: Overlap between chunks in tokens
    
    Returns:
        List of stats dicts for each volume
    """
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)
    
    # Find all PDF files
    pdf_files = sorted(Path(input_dir).glob('*.pdf'))
    
    if not pdf_files:
        print(f"❌ No PDF files found in {input_dir}")
        return []
    
    print(f"📚 Found {len(pdf_files)} PDF volumes to process")
    
    all_stats = []
    
    for pdf_path in pdf_files:
        # Extract volume number from filename (e.g., "1.pdf" -> 1)
        try:
            volume_num = int(pdf_path.stem)
        except ValueError:
            # Fallback: use index
            volume_num = pdf_files.index(pdf_path) + 1
        
        stats = process_volume(
            pdf_path=str(pdf_path),
            volume_number=volume_num,
            output_dir=output_dir,
            chunk_size=chunk_size,
            overlap=overlap
        )
        all_stats.append(stats)
    
    # Save summary
    summary_path = os.path.join(output_dir, 'processing_summary.json')
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump({
            'processed_at': datetime.now().isoformat(),
            'total_volumes': len(all_stats),
            'total_chunks': sum(s['chunk_count'] for s in all_stats),
            'total_tokens': sum(s['total_tokens'] for s in all_stats),
            'volumes': all_stats
        }, f, ensure_ascii=False, indent=2)
    
    print(f"\n{'='*60}")
    print(f"📊 PROCESSING COMPLETE")
    print(f"{'='*60}")
    print(f"Volumes processed: {len(all_stats)}")
    print(f"Total chunks: {sum(s['chunk_count'] for s in all_stats)}")
    print(f"Total tokens: {sum(s['total_tokens'] for s in all_stats):,}")
    print(f"Summary saved to: {summary_path}")
    
    return all_stats


# =============================================================================
# CLI ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Process HS Dictionary PDFs")
    parser.add_argument(
        '--input-dir',
        default='../data/chu_giai',
        help='Directory containing HS Dictionary PDFs'
    )
    parser.add_argument(
        '--output-dir',
        default='../data/extracted/chu_giai_hs',
        help='Output directory for extracted text and chunks'
    )
    parser.add_argument(
        '--chunk-size',
        type=int,
        default=800,
        help='Target chunk size in tokens (default: 800)'
    )
    parser.add_argument(
        '--overlap',
        type=int,
        default=100,
        help='Overlap between chunks in tokens (default: 100)'
    )
    
    args = parser.parse_args()
    
    # Convert relative paths to absolute
    script_dir = os.path.dirname(os.path.abspath(__file__))
    input_dir = os.path.normpath(os.path.join(script_dir, args.input_dir))
    output_dir = os.path.normpath(os.path.join(script_dir, args.output_dir))
    
    print(f"Input directory: {input_dir}")
    print(f"Output directory: {output_dir}")
    
    process_all_volumes(
        input_dir=input_dir,
        output_dir=output_dir,
        chunk_size=args.chunk_size,
        overlap=args.overlap
    )
