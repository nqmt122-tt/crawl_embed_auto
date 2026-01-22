"""
Utility functions for HTML cleaning and text extraction.
Enhanced for RAG processing with promotional content removal and date parsing.
"""

from bs4 import BeautifulSoup
import html
import re
from datetime import datetime
from typing import Optional, Tuple


# =============================================================================
# PROMOTIONAL CONTENT PATTERNS (Vietnamese)
# =============================================================================

# Keywords indicating promotional/advertising content
PROMOTIONAL_KEYWORDS = [
    # Course signup
    'đăng ký', 'gọi ngay', 'liên hệ tư vấn', 'inbox', 'hotline',
    'đăng ký ngay', 'liên hệ ngay', 'tư vấn miễn phí',
    # Pricing
    'học phí', 'giảm giá', 'khuyến mãi', 'ưu đãi', 'giá rẻ',
    'triệu đồng', 'vnđ', 'vnd',
    # CTAs
    'xem thêm khóa học', 'nhấn vào đây', 'click vào đây',
    'tham gia ngay', 'đừng bỏ lỡ',
    # Social
    'theo dõi', 'like fanpage', 'subscribe', 'share bài viết',
]

# Phone number pattern (Vietnamese format)
PHONE_PATTERN = re.compile(r'0[0-9]{9,10}')

# Common promotional section markers
PROMO_SECTION_MARKERS = [
    'thông tin liên hệ', 'liên hệ với chúng tôi',
    'đăng ký khóa học', 'khóa học liên quan',
    'bài viết liên quan', 'xem thêm',
    'đọc thêm', 'tin liên quan', 'có thể bạn quan tâm',
    'bài viết mới nhất', 'bài viết cùng chuyên mục',
]


# =============================================================================
# DATE PARSING
# =============================================================================

# Vietnamese month names (full)
VIETNAMESE_MONTHS_FULL = {
    'tháng 1': 1, 'tháng 2': 2, 'tháng 3': 3, 'tháng 4': 4,
    'tháng 5': 5, 'tháng 6': 6, 'tháng 7': 7, 'tháng 8': 8,
    'tháng 9': 9, 'tháng 10': 10, 'tháng 11': 11, 'tháng 12': 12,
}

# Vietnamese month abbreviations
VIETNAMESE_MONTHS_ABBREV = {
    'thg 1': 1, 'thg 2': 2, 'thg 3': 3, 'thg 4': 4,
    'thg 5': 5, 'thg 6': 6, 'thg 7': 7, 'thg 8': 8,
    'thg 9': 9, 'thg 10': 10, 'thg 11': 11, 'thg 12': 12,
    'th1': 1, 'th2': 2, 'th3': 3, 'th4': 4,
    'th5': 5, 'th6': 6, 'th7': 7, 'th8': 8,
    'th9': 9, 'th10': 10, 'th11': 11, 'th12': 12,
}

# English month abbreviations
ENGLISH_MONTHS = {
    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4,
    'may': 5, 'jun': 6, 'jul': 7, 'aug': 8,
    'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
}


def parse_date_to_iso(date_str: str, date_source: str = None) -> Optional[str]:
    """
    Parse various date formats to ISO 8601 string.
    Returns None if parsing fails.
    
    Supported formats:
    - ISO 8601: 2025-01-19T00:00:00+07:00
    - Vietnamese full: 22 Tháng 8 2025
    - Vietnamese abbrev: 23 thg 2, 2025 or 13 Th7
    - English short: 04 Mar
    - DD/MM/YYYY: 19/01/2025
    """
    if not date_str:
        return None
    
    date_str = date_str.strip()
    
    # Already ISO format
    if re.match(r'^\d{4}-\d{2}-\d{2}', date_str):
        try:
            # Parse and normalize
            if 'T' in date_str:
                dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
            else:
                dt = datetime.strptime(date_str[:10], '%Y-%m-%d')
            return dt.strftime('%Y-%m-%dT%H:%M:%S+07:00')
        except:
            return date_str  # Return as-is if already valid
    
    date_lower = date_str.lower()
    current_year = datetime.now().year
    
    # Vietnamese full month: "22 Tháng 8 2025"
    match = re.search(r'(\d{1,2})\s*(tháng\s*\d{1,2})\s*(\d{4})?', date_lower)
    if match:
        day = int(match.group(1))
        month_str = match.group(2).replace(' ', ' ')
        month = VIETNAMESE_MONTHS_FULL.get(month_str)
        year = int(match.group(3)) if match.group(3) else current_year
        if month and 1 <= day <= 31:
            try:
                dt = datetime(year, month, day)
                return dt.strftime('%Y-%m-%dT00:00:00+07:00')
            except:
                pass
    
    # Vietnamese abbreviated: "23 thg 2, 2025" or "13 Th7"
    match = re.search(r'(\d{1,2})\s*thg?\s*(\d{1,2})[,\s]*(\d{4})?', date_lower)
    if match:
        day = int(match.group(1))
        month = int(match.group(2))
        year = int(match.group(3)) if match.group(3) else current_year
        if 1 <= month <= 12 and 1 <= day <= 31:
            try:
                dt = datetime(year, month, day)
                return dt.strftime('%Y-%m-%dT00:00:00+07:00')
            except:
                pass
    
    # English short: "04 Mar" or "04 Mar 2025"
    match = re.search(r'(\d{1,2})\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\s*(\d{4})?', date_lower)
    if match:
        day = int(match.group(1))
        month = ENGLISH_MONTHS.get(match.group(2))
        year = int(match.group(3)) if match.group(3) else current_year
        if month and 1 <= day <= 31:
            try:
                dt = datetime(year, month, day)
                return dt.strftime('%Y-%m-%dT00:00:00+07:00')
            except:
                pass
    
    # DD/MM/YYYY or DD-MM-YYYY
    match = re.search(r'(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})', date_str)
    if match:
        day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
        if 1 <= month <= 12 and 1 <= day <= 31:
            try:
                dt = datetime(year, month, day)
                return dt.strftime('%Y-%m-%dT00:00:00+07:00')
            except:
                pass
    
    return None


# =============================================================================
# PROMOTIONAL CONTENT REMOVAL
# =============================================================================

def count_promotional_keywords(text: str) -> int:
    """Count how many promotional keywords appear in text."""
    text_lower = text.lower()
    count = 0
    for keyword in PROMOTIONAL_KEYWORDS:
        if keyword in text_lower:
            count += 1
    # Also count phone numbers
    count += len(PHONE_PATTERN.findall(text))
    return count


def is_promotional_paragraph(text: str, threshold: int = 3) -> bool:
    """
    Determine if a paragraph is promotional.
    Returns True if it contains >= threshold promotional keywords.
    """
    return count_promotional_keywords(text) >= threshold


def remove_promotional_content(text: str, threshold: int = 3) -> str:
    """
    Remove promotional paragraphs from text.
    A paragraph is considered promotional if it contains >= threshold promotional keywords.
    """
    if not text:
        return ""
    
    # Split by double newlines or single newlines
    paragraphs = re.split(r'\n\s*\n|\n', text)
    
    cleaned_paragraphs = []
    skip_rest = False
    
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        
        # Check if this is a promotional section header
        para_lower = para.lower()
        if any(marker in para_lower for marker in PROMO_SECTION_MARKERS):
            skip_rest = True  # Skip everything after promotional section markers
            continue
        
        if skip_rest:
            continue
            
        # Check if paragraph is promotional
        if is_promotional_paragraph(para, threshold):
            continue
        
        cleaned_paragraphs.append(para)
    
    return '\n\n'.join(cleaned_paragraphs)


# =============================================================================
# HTML CLEANING
# =============================================================================

def clean_html(html_content: str) -> str:
    """
    Clean HTML content by removing scripts, styles, ads, and navigation.
    Returns plain text.
    """
    if not html_content:
        return ""
    
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Remove unwanted tags
    for tag in soup.find_all(['script', 'style', 'nav', 'header', 'footer', 
                               'aside', 'noscript', 'iframe', 'form']):
        tag.decompose()
    
    # Remove elements with common ad/nav class names
    ad_patterns = ['ad', 'advertisement', 'banner', 'sidebar', 'menu', 
                   'navigation', 'social', 'share', 'comment', 'related']
    for pattern in ad_patterns:
        for element in soup.find_all(class_=re.compile(pattern, re.I)):
            element.decompose()
        for element in soup.find_all(id=re.compile(pattern, re.I)):
            element.decompose()
    
    # Get text
    # Use newline separator to preserve paragraph structure
    text = soup.get_text(separator='\n', strip=True)
    
    # Normalize whitespace but keep newlines
    # Replace 3+ newlines with 2
    text = re.sub(r'\n{3,}', '\n\n', text)
    
    # Decode HTML entities
    text = html.unescape(text)
    
    return text.strip()


def extract_article_body(html_content: str) -> str:
    """
    Try to extract just the main article body from HTML.
    Falls back to clean_html if no article body found.
    """
    if not html_content:
        return ""
    
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Common article container selectors
    article_selectors = [
        'article',
        '.article-content',
        '.post-content',
        '.entry-content',
        '.content-area',
        '#content',
        'main',
    ]
    
    for selector in article_selectors:
        if selector.startswith('.') or selector.startswith('#'):
            element = soup.select_one(selector)
        else:
            element = soup.find(selector)
        
        if element:
            # We want to clean the inner HTML of this element
            # But converting to str and re-parsing is inefficient and might lose context
            # Better to pass the string representation to clean_html if it's not too big
            return clean_html(str(element))
    
    # Fallback: clean entire HTML
    return clean_html(html_content)


# =============================================================================
# RAG-OPTIMIZED CLEANING
# =============================================================================

def clean_for_rag(html_content: str, remove_promos: bool = True) -> str:
    """
    Full cleaning pipeline for RAG:
    1. Extract article body (or clean full HTML)
    2. Remove promotional content
    3. Normalize text
    
    Returns clean, RAG-ready text.
    """
    if not html_content:
        return ""
    
    # Step 1: Clean HTML to text
    text = extract_article_body(html_content)
    
    if not text:
        return ""
    
    # Step 2: Remove promotional content
    if remove_promos:
        text = remove_promotional_content(text)
    
    # Step 3: Final normalization
    # Collapse multiple spaces/newlines
    text = re.sub(r'\n\s*\n', '\n\n', text)
    text = re.sub(r' +', ' ', text)
    
    return text.strip()


def count_words(text: str) -> int:
    """Count words in text."""
    if not text:
        return 0
    return len(text.split())

