"""
PTPL (Phân tích phân loại) Document Processor
Extracts structured metadata from customs classification rulings.
"""

import json
import re
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict


@dataclass
class PTLPRuling:
    """Structured representation of a PTPL ruling document."""
    hs_code: Optional[str]
    product_declared: Optional[str]
    analysis_result: Optional[str]
    issuing_date: Optional[str]
    issuing_unit: Optional[str]
    company: Optional[str]
    full_text: str
    source_file: str
    char_count: int
    word_count: int


class PTLPExtractor:
    """Extract structured metadata from PTPL ruling documents."""
    
    # HS Code patterns: 4 digits, dot, 2 digits, dot, 2 digits (e.g., 3907.40.00)
    HS_CODE_PATTERN = re.compile(r'\b(\d{4}\.\d{2}\.\d{2})\b')
    
    # Alternative HS patterns (without dots or partial)
    HS_CODE_ALT_PATTERN = re.compile(r'\b(\d{4}\s*\.\s*\d{2}(?:\s*\.\s*\d{2})?)\b')
    
    # Date patterns for Vietnamese format
    DATE_PATTERNS = [
        # "ngày 16 tháng 10 năm 2024"
        re.compile(r'ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})'),
        # "16/10/2024" or "16-10-2024"
        re.compile(r'(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})'),
    ]
    
    # Product name pattern
    PRODUCT_PATTERNS = [
        re.compile(r'(?:Tên mẫu khai báo|Tên hàng|Tên mẫu)[:\s]*([^\n]+)', re.IGNORECASE),
        re.compile(r'1[.,]\s*(?:Tên mẫu khai báo|Tên hàng)[:\s]*([^\n]+)', re.IGNORECASE),
    ]
    
    # Analysis result pattern
    ANALYSIS_PATTERNS = [
        re.compile(r'(?:Kết quả phân tích|Kết quả)[:\s]*([^\n]+(?:\n(?![0-9]+[.,])[^\n]+)*)', re.IGNORECASE),
        re.compile(r'(?:\d+[.,]\s*)?Kết quả phân tích[:\s]*([^\n]+)', re.IGNORECASE),
    ]
    
    # Issuing unit patterns
    UNIT_PATTERNS = [
        re.compile(r'(Chi cục Kiểm định[^\n,]+)', re.IGNORECASE),
        re.compile(r'(Cục Kiểm định Hải quan[^\n,]*)', re.IGNORECASE),
    ]
    
    # Company pattern
    COMPANY_PATTERNS = [
        re.compile(r'(?:Đơn vị XK, NK|Tổ chức, cá nhân|Đơn vị)[:/\s]*([^\n]+)', re.IGNORECASE),
        re.compile(r'(?:Công ty|TNHH|Cổ phần)[^\n]+', re.IGNORECASE),
    ]
    
    def extract_hs_code(self, text: str) -> Optional[str]:
        """Extract HS code from text."""
        # First try the standard format
        match = self.HS_CODE_PATTERN.search(text)
        if match:
            return match.group(1)
        
        # Try alternative format
        match = self.HS_CODE_ALT_PATTERN.search(text)
        if match:
            # Clean up any spaces
            code = match.group(1).replace(' ', '')
            return code
        
        return None
    
    def extract_date(self, text: str) -> Optional[str]:
        """Extract date from text and return in ISO format."""
        for pattern in self.DATE_PATTERNS:
            match = pattern.search(text)
            if match:
                groups = match.groups()
                if len(groups) == 3:
                    day, month, year = groups
                    try:
                        date = datetime(int(year), int(month), int(day))
                        return date.strftime('%Y-%m-%d')
                    except ValueError:
                        continue
        return None
    
    def extract_product_name(self, text: str) -> Optional[str]:
        """Extract product name from text."""
        for pattern in self.PRODUCT_PATTERNS:
            match = pattern.search(text)
            if match:
                product = match.group(1).strip()
                # Clean up - remove trailing punctuation and limit length
                product = re.sub(r'[.\s]+$', '', product)
                return product[:500] if len(product) > 500 else product
        return None
    
    def extract_analysis_result(self, text: str) -> Optional[str]:
        """Extract analysis result from text."""
        for pattern in self.ANALYSIS_PATTERNS:
            match = pattern.search(text)
            if match:
                result = match.group(1).strip()
                # Clean up multiple whitespace
                result = re.sub(r'\s+', ' ', result)
                return result[:1000] if len(result) > 1000 else result
        return None
    
    def extract_issuing_unit(self, text: str) -> Optional[str]:
        """Extract issuing unit from text."""
        for pattern in self.UNIT_PATTERNS:
            match = pattern.search(text)
            if match:
                return match.group(1).strip()
        return None
    
    def extract_company(self, text: str) -> Optional[str]:
        """Extract company name from text."""
        for pattern in self.COMPANY_PATTERNS:
            match = pattern.search(text)
            if match:
                company = match.group(1).strip() if match.lastindex else match.group(0).strip()
                return company[:300] if len(company) > 300 else company
        return None
    
    def process_document(self, doc: Dict[str, Any]) -> PTLPRuling:
        """Process a single PTPL document and extract metadata."""
        text = doc.get('text', '')
        
        return PTLPRuling(
            hs_code=self.extract_hs_code(text),
            product_declared=self.extract_product_name(text),
            analysis_result=self.extract_analysis_result(text),
            issuing_date=self.extract_date(text),
            issuing_unit=self.extract_issuing_unit(text),
            company=self.extract_company(text),
            full_text=text,
            source_file=doc.get('filename', ''),
            char_count=doc.get('char_count', len(text)),
            word_count=doc.get('word_count', len(text.split()))
        )
    
    def process_file(self, file_path: Path) -> Optional[PTLPRuling]:
        """Process a single JSON file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                doc = json.load(f)
            return self.process_document(doc)
        except Exception as e:
            print(f"Error processing {file_path}: {e}")
            return None


def process_all_ptpl(
    input_dir: str = "/Volumes/Personal/Coding/3/data/pdf_extracted",
    output_file: str = "/Volumes/Personal/Coding/3/data/processed/ptpl_structured.jsonl"
) -> Dict[str, int]:
    """
    Process all PTPL documents and save structured data.
    
    Returns statistics about the processing.
    """
    input_path = Path(input_dir)
    output_path = Path(output_file)
    
    # Create output directory if needed
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    extractor = PTLPExtractor()
    
    stats = {
        'total': 0,
        'processed': 0,
        'with_hs_code': 0,
        'with_product': 0,
        'with_date': 0,
        'errors': 0
    }
    
    json_files = list(input_path.glob('*.json'))
    print(f"Found {len(json_files)} JSON files to process")
    
    with open(output_path, 'w', encoding='utf-8') as out_f:
        for file_path in json_files:
            stats['total'] += 1
            
            ruling = extractor.process_file(file_path)
            
            if ruling:
                stats['processed'] += 1
                if ruling.hs_code:
                    stats['with_hs_code'] += 1
                if ruling.product_declared:
                    stats['with_product'] += 1
                if ruling.issuing_date:
                    stats['with_date'] += 1
                
                # Write as JSONL
                out_f.write(json.dumps(asdict(ruling), ensure_ascii=False) + '\n')
            else:
                stats['errors'] += 1
            
            # Progress update every 500 files
            if stats['total'] % 500 == 0:
                print(f"Processed {stats['total']} files...")
    
    print(f"\n=== Processing Complete ===")
    print(f"Total files: {stats['total']}")
    print(f"Successfully processed: {stats['processed']}")
    print(f"With HS code: {stats['with_hs_code']} ({100*stats['with_hs_code']/max(1,stats['processed']):.1f}%)")
    print(f"With product name: {stats['with_product']} ({100*stats['with_product']/max(1,stats['processed']):.1f}%)")
    print(f"With date: {stats['with_date']} ({100*stats['with_date']/max(1,stats['processed']):.1f}%)")
    print(f"Errors: {stats['errors']}")
    print(f"\nOutput saved to: {output_path}")
    
    return stats


if __name__ == "__main__":
    process_all_ptpl()
