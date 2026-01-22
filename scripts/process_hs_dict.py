"""
HS Dictionary (Chú giải HS) Chapter Processor
Splits large HS annotation documents into semantic chunks by chapter/section.
"""

import json
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict


@dataclass
class HSChunk:
    """A chunk from the HS Dictionary."""
    part_number: Optional[str]
    chapter_number: Optional[str]
    section_title: str
    content: str
    parent_context: str
    source_file: str
    chunk_index: int
    char_count: int


class HSDictionaryProcessor:
    """Process HS Dictionary documents into semantic chunks."""
    
    # Patterns for splitting
    PART_PATTERN = re.compile(r'^##?\s*(PHẦN\s+[IVXLC]+)[:\s]*(.*?)$', re.MULTILINE | re.IGNORECASE)
    CHAPTER_PATTERN = re.compile(r'^##?\s*(Chương\s+\d+)[:\s]*(.*?)$', re.MULTILINE | re.IGNORECASE)
    SECTION_PATTERN = re.compile(r'^##\s+(.+)$', re.MULTILINE)
    HEADING_PATTERN = re.compile(r'^(\d{2}\.\d{2})\s*[-–]\s*(.+)$', re.MULTILINE)
    
    def __init__(self, max_chunk_size: int = 2000, min_chunk_size: int = 200):
        self.max_chunk_size = max_chunk_size
        self.min_chunk_size = min_chunk_size
    
    def extract_structure(self, text: str) -> Dict[str, Any]:
        """Extract the hierarchical structure from the text."""
        structure = {
            'parts': [],
            'chapters': [],
            'sections': []
        }
        
        # Find all parts
        for match in self.PART_PATTERN.finditer(text):
            structure['parts'].append({
                'number': match.group(1),
                'title': match.group(2).strip(),
                'start': match.start(),
                'end': match.end()
            })
        
        # Find all chapters
        for match in self.CHAPTER_PATTERN.finditer(text):
            structure['chapters'].append({
                'number': match.group(1),
                'title': match.group(2).strip(),
                'start': match.start(),
                'end': match.end()
            })
        
        # Find all sections
        for match in self.SECTION_PATTERN.finditer(text):
            structure['sections'].append({
                'title': match.group(1).strip(),
                'start': match.start(),
                'end': match.end()
            })
        
        return structure
    
    def find_parent_context(self, position: int, structure: Dict) -> str:
        """Find the parent part and chapter for a given position."""
        current_part = None
        current_chapter = None
        
        for part in structure['parts']:
            if part['start'] <= position:
                current_part = f"{part['number']}: {part['title']}"
            else:
                break
        
        for chapter in structure['chapters']:
            if chapter['start'] <= position:
                current_chapter = f"{chapter['number']}: {chapter['title']}"
            else:
                break
        
        parts = []
        if current_part:
            parts.append(current_part)
        if current_chapter:
            parts.append(current_chapter)
        
        return " > ".join(parts) if parts else "Chú giải HS"
    
    def split_by_sections(self, text: str, source_file: str) -> List[HSChunk]:
        """Split text into chunks by section headers."""
        chunks = []
        structure = self.extract_structure(text)
        
        # Get all split points (sections)
        split_points = []
        for section in structure['sections']:
            split_points.append({
                'title': section['title'],
                'start': section['start']
            })
        
        # Sort by position
        split_points.sort(key=lambda x: x['start'])
        
        # Create chunks
        for i, point in enumerate(split_points):
            start = point['start']
            end = split_points[i + 1]['start'] if i + 1 < len(split_points) else len(text)
            
            content = text[start:end].strip()
            
            # Skip very small chunks
            if len(content) < self.min_chunk_size:
                continue
            
            # If chunk is too large, split further
            if len(content) > self.max_chunk_size:
                sub_chunks = self._split_large_chunk(content, point['title'], source_file, structure, start, len(chunks))
                chunks.extend(sub_chunks)
            else:
                parent_context = self.find_parent_context(start, structure)
                chunks.append(HSChunk(
                    part_number=self._extract_part_number(parent_context),
                    chapter_number=self._extract_chapter_number(parent_context),
                    section_title=point['title'][:200],
                    content=content,
                    parent_context=parent_context,
                    source_file=source_file,
                    chunk_index=len(chunks),
                    char_count=len(content)
                ))
        
        return chunks
    
    def _split_large_chunk(self, content: str, title: str, source_file: str, 
                           structure: Dict, position: int, base_index: int) -> List[HSChunk]:
        """Split a large chunk into smaller pieces."""
        chunks = []
        parent_context = self.find_parent_context(position, structure)
        
        # Try to split by paragraphs
        paragraphs = content.split('\n\n')
        current_chunk = ""
        
        for para in paragraphs:
            if len(current_chunk) + len(para) < self.max_chunk_size:
                current_chunk += para + "\n\n"
            else:
                if current_chunk.strip():
                    chunks.append(HSChunk(
                        part_number=self._extract_part_number(parent_context),
                        chapter_number=self._extract_chapter_number(parent_context),
                        section_title=f"{title[:180]} (part {len(chunks)+1})",
                        content=current_chunk.strip(),
                        parent_context=parent_context,
                        source_file=source_file,
                        chunk_index=base_index + len(chunks),
                        char_count=len(current_chunk)
                    ))
                current_chunk = para + "\n\n"
        
        # Don't forget the last chunk
        if current_chunk.strip() and len(current_chunk) >= self.min_chunk_size:
            chunks.append(HSChunk(
                part_number=self._extract_part_number(parent_context),
                chapter_number=self._extract_chapter_number(parent_context),
                section_title=f"{title[:180]} (part {len(chunks)+1})",
                content=current_chunk.strip(),
                parent_context=parent_context,
                source_file=source_file,
                chunk_index=base_index + len(chunks),
                char_count=len(current_chunk)
            ))
        
        return chunks
    
    def _extract_part_number(self, context: str) -> Optional[str]:
        """Extract part number from context string."""
        match = re.search(r'PHẦN\s+([IVXLC]+)', context, re.IGNORECASE)
        return match.group(1) if match else None
    
    def _extract_chapter_number(self, context: str) -> Optional[str]:
        """Extract chapter number from context string."""
        match = re.search(r'Chương\s+(\d+)', context, re.IGNORECASE)
        return match.group(1) if match else None
    
    def process_file(self, file_path: Path) -> List[HSChunk]:
        """Process a single HS Dictionary JSON file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                doc = json.load(f)
            
            text = doc.get('text', '')
            filename = doc.get('filename', file_path.name)
            
            return self.split_by_sections(text, filename)
        except Exception as e:
            print(f"Error processing {file_path}: {e}")
            return []


def process_all_hs_dict(
    input_dir: str = "/Volumes/Personal/Coding/3/data/extracted/chu_giai_hs",
    output_file: str = "/Volumes/Personal/Coding/3/data/processed/hs_dictionary_chunks.jsonl"
) -> Dict[str, int]:
    """
    Process all HS Dictionary documents and save chunks.
    
    Returns statistics about the processing.
    """
    input_path = Path(input_dir)
    output_path = Path(output_file)
    
    # Create output directory if needed
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    processor = HSDictionaryProcessor(max_chunk_size=2000, min_chunk_size=200)
    
    stats = {
        'files_processed': 0,
        'total_chunks': 0,
        'total_chars': 0
    }
    
    json_files = list(input_path.glob('*.json'))
    print(f"Found {len(json_files)} HS Dictionary files to process")
    
    with open(output_path, 'w', encoding='utf-8') as out_f:
        for file_path in sorted(json_files):
            print(f"Processing: {file_path.name}")
            
            chunks = processor.process_file(file_path)
            
            stats['files_processed'] += 1
            stats['total_chunks'] += len(chunks)
            
            for chunk in chunks:
                stats['total_chars'] += chunk.char_count
                out_f.write(json.dumps(asdict(chunk), ensure_ascii=False) + '\n')
            
            print(f"  -> Created {len(chunks)} chunks")
    
    print(f"\n=== Processing Complete ===")
    print(f"Files processed: {stats['files_processed']}")
    print(f"Total chunks created: {stats['total_chunks']}")
    print(f"Total characters: {stats['total_chars']:,}")
    print(f"Average chunk size: {stats['total_chars'] // max(1, stats['total_chunks']):,} chars")
    print(f"\nOutput saved to: {output_path}")
    
    return stats


if __name__ == "__main__":
    process_all_hs_dict()
