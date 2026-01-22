"""
Camnang XNK-Logistics Crawler
Crawls category pages, extracts article content, and downloads embedded PDFs.
Storage: Local JSON + PDF files (no database integration yet)

Features:
- Stealth mode: rotating user-agents, browser-like headers
- PDF detection and download
- Incremental crawling (skips already-crawled articles)
"""

import requests
from bs4 import BeautifulSoup
import time
import random
import re
import os
import json
from datetime import datetime
from urllib.parse import urlparse, parse_qs, unquote
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ============================================================================
# CONFIGURATION
# ============================================================================

BASE_URL = 'https://camnangxnk-logistics.net'
DELAY_BETWEEN_ARTICLES = (2, 4)   # Reduced delay for speed
DELAY_BETWEEN_PAGES = (3, 6)      # Reduced delay for speed
MAX_PAGES = None                   # Set to None for all pages, or number for testing
REQUEST_TIMEOUT = 60               # Increased timeout
SOURCE_NAME = 'camnang'

# Output directories
OUTPUT_DIR = '/Volumes/Personal/Coding/3/websites/camnang/data'
PDF_DIR = os.path.join(OUTPUT_DIR, 'pdfs')
JSON_FILE = os.path.join(OUTPUT_DIR, 'articles.json')

# ============================================================================
# STEALTH SETTINGS - Rotate user agents and headers to avoid detection
# ============================================================================

# Pool of realistic User-Agents (Chrome, Firefox, Safari on different OS)
USER_AGENTS = [
    # Chrome on Mac
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    # Chrome on Windows
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    # Firefox on Mac
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0',
    # Firefox on Windows
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    # Safari on Mac
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
    # Edge on Windows
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
]

# Browser-like headers to send with each request
def get_headers(referer=None):
    """Generate browser-like headers with a random user agent."""
    headers = {
        'User-Agent': random.choice(USER_AGENTS),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'same-origin',
        'Sec-Fetch-User': '?1',
        'Cache-Control': 'max-age=0',
    }
    if referer:
        headers['Referer'] = referer
    return headers

# Optional: Proxy support (set to None to disable, or a proxy URL)
# Example: 'http://user:pass@proxy.example.com:8080'
PROXY = None

def get_proxies():
    """Return proxy configuration if set."""
    if PROXY:
        return {'http': PROXY, 'https': PROXY}
    return None


def ensure_dirs():
    """Create output directories if they don't exist."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(PDF_DIR, exist_ok=True)


def get_session():
    """Create a requests session with retry logic."""
    session = requests.Session()
    retries = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )
    adapter = HTTPAdapter(max_retries=retries)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    # Set a default user agent, though we should ideally rotate per request
    session.headers.update({'User-Agent': random.choice(USER_AGENTS)})
    return session


def parse_date(date_str):
    """
    Parse date format 'DD/MM/YYYY' to ISO format.
    Returns (iso_date_string, source_type) or (None, None)
    """
    if not date_str:
        return None, None
    
    # Pattern: "12/01/2026" (DD/MM/YYYY)
    match = re.match(r'(\d{1,2})/(\d{1,2})/(\d{4})', date_str.strip())
    if match:
        day = int(match.group(1))
        month = int(match.group(2))
        year = int(match.group(3))
        
        try:
            dt = datetime(year, month, day)
            return dt.isoformat(), 'listing_page'
        except ValueError:
            pass
    
    return None, None


def clean_content(html_content):
    """Cleans up the HTML content by removing media and unwanted attributes."""
    if not html_content:
        return ""
    
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Remove iframes (PDFs are handled separately)
    for iframe in soup.find_all('iframe'):
        iframe.decompose()
    
    # Remove other media elements
    for media in soup.find_all(['img', 'video', 'audio', 'source', 'picture', 'figure', 'figcaption']):
        media.decompose()
    
    # Remove unwanted elements
    for unwanted in soup.select('.share-icons, .blog-share, .social-icons'):
        unwanted.decompose()
    
    # List of attributes to remove
    attrs_to_remove = ['data-start', 'data-end', 'style', 'class', 'id', 'data-id', 'data-slug',
                       'srcset', 'sizes', 'loading', 'decoding', 'width', 'height', 'alt']
    
    for tag in soup.find_all(True):
        for attr in list(tag.attrs.keys()):
            if attr in attrs_to_remove or attr.startswith('data-'):
                del tag.attrs[attr]
        
        # Unwrap empty spans
        if tag.name == 'span' and not tag.attrs:
            tag.unwrap()
    
    return str(soup).strip()


def extract_pdf_urls(soup):
    """
    Extract PDF URLs from the page.
    Returns list of direct PDF URLs.
    """
    pdf_urls = []
    
    # Method 1: Look for pdfembed-iframe iframes
    for iframe in soup.select('iframe.pdfembed-iframe'):
        src = iframe.get('src', '')
        if src:
            # Parse the src URL to extract the actual PDF URL
            # Format: https://camnangxnk-logistics.net?url=https%3A%2F%2F...pdf&pdfID=2
            parsed = urlparse(src)
            params = parse_qs(parsed.query)
            if 'url' in params:
                pdf_url = unquote(params['url'][0])
                if pdf_url.endswith('.pdf'):
                    pdf_urls.append(pdf_url)
    
    # Method 2: Look for direct PDF links
    for link in soup.find_all('a', href=True):
        href = link.get('href', '')
        if href.endswith('.pdf'):
            # Make absolute URL if needed
            if href.startswith('/'):
                href = BASE_URL + href
            pdf_urls.append(href)
    
    return list(set(pdf_urls))  # Remove duplicates


def download_pdf(session, pdf_url, article_slug):
    """
    Download a PDF file and save to the PDF directory.
    Returns the local filename or None if failed.
    """
    try:
        # Extract original filename from URL
        parsed = urlparse(pdf_url)
        original_filename = os.path.basename(parsed.path)
        
        # Create a unique filename using article slug
        safe_slug = re.sub(r'[^\w\-]', '_', article_slug)[:50]
        filename = f"{safe_slug}_{original_filename}"
        filepath = os.path.join(PDF_DIR, filename)
        
        # Skip if already downloaded
        if os.path.exists(filepath):
            print(f"      PDF already exists: {filename}")
            return filename
        
        # Download the PDF
        response = session.get(pdf_url, timeout=60)
        response.raise_for_status()
        
        with open(filepath, 'wb') as f:
            f.write(response.content)
        
        size_kb = len(response.content) / 1024
        print(f"      ✓ Downloaded PDF: {filename} ({size_kb:.1f} KB)")
        return filename
        
    except Exception as e:
        print(f"      ✗ Failed to download PDF: {e}")
        return None


def fetch_article_content(session, url):
    """
    Fetches the article page and extracts content + PDF URLs.
    Returns (cleaned_content, list_of_pdf_filenames, list_of_pdf_urls)
    """
    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extract content
        content_div = soup.select_one('.entry-content.single-page')
        raw_content = str(content_div) if content_div else ""
        
        # Extract PDF URLs before cleaning
        pdf_urls = extract_pdf_urls(soup)
        
        # Clean the content
        cleaned_content = clean_content(raw_content)
        
        # Get article slug for PDF naming
        article_slug = url.rstrip('/').split('/')[-1]
        
        # Download PDFs
        downloaded_pdfs = []
        for pdf_url in pdf_urls:
            filename = download_pdf(session, pdf_url, article_slug)
            if filename:
                downloaded_pdfs.append(filename)
        
        return cleaned_content, downloaded_pdfs, pdf_urls
        
    except Exception as e:
        print(f"    ✗ Error fetching {url}: {e}")
        return "", [], []


def parse_category_page(session, url):
    """
    Parses a category page URL to extract article metadata and the next page URL.
    """
    print(f"\n📄 Crawling category page: {url}")
    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        articles = []
        post_items = soup.select('.col.post-item')
        
        for item in post_items:
            try:
                # Find article link
                link_tag = item.select_one('h5.post-title a.plain')
                if not link_tag:
                    link_tag = item.select_one('a.plain')
                if not link_tag:
                    continue
                
                article_url = link_tag.get('href')
                title = link_tag.get_text(strip=True)
                
                # Extract date (format: "12/01/2026")
                date_tag = item.select_one('.post-meta')
                date_text = date_tag.get_text(strip=True) if date_tag else ""
                created_at, date_source = parse_date(date_text)
                
                # Extract excerpt
                excerpt_tag = item.select_one('.from_the_blog_excerpt')
                excerpt = excerpt_tag.get_text(strip=True) if excerpt_tag else ""
                
                articles.append({
                    'url': article_url,
                    'title': title,
                    'date_text': date_text,
                    'created_at': created_at,
                    'date_source': date_source,
                    'excerpt': excerpt
                })
            except Exception as e:
                print(f"  ✗ Error parsing item: {e}")
        
        # Find next page link
        next_page_link = soup.select_one('a.next.page-number')
        next_url = next_page_link.get('href') if next_page_link else None
        
        return articles, next_url
        
    except Exception as e:
        print(f"  ✗ Error parsing category page {url}: {e}")
        return [], None


def load_existing_articles():
    """Load existing articles from JSON file."""
    if os.path.exists(JSON_FILE):
        try:
            with open(JSON_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return []


def save_articles(articles):
    """Save articles to JSON file."""
    with open(JSON_FILE, 'w', encoding='utf-8') as f:
        json.dump(articles, f, ensure_ascii=False, indent=2)


    return

STATE_FILE = os.path.join(OUTPUT_DIR, 'crawl_state.json')

def load_state():
    """Load the last crawled page for each category."""
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return {}

def save_state(state):
    """Save the current crawl state."""
    with open(STATE_FILE, 'w') as f:
        json.dump(state, f, indent=2)

def crawl_category(session, start_url, category_name=None, category_slug=None):
    """
    Crawl all pages of a category, supporting resume.
    Returns list of processed articles.
    """
    # Load existing articles to avoid duplicates
    existing = load_existing_articles()
    existing_urls = {a['url'] for a in existing}
    
    # Load state to resume
    state = load_state()
    start_page = state.get(category_slug, 1)
    
    # If resuming from page > 1, reconstruct URL
    # Format: https://camnangxnk-logistics.net/phan-tich-phan-loai/page/12/
    current_url = start_url
    if start_page > 1:
        current_url = f"{start_url.rstrip('/')}/page/{start_page}/"
        print(f"  ➜ Resuming {category_name} from page {start_page}...")

    all_articles = existing.copy()
    page_count = 0
    new_articles = 0
    pdf_count = 0
    skipped = 0
    
    current_page_num = start_page
    
    while current_url:
        articles_meta, next_url = parse_category_page(session, current_url)
        
        if not articles_meta:
            print("  No articles found on this page.")
        else:
            print(f"  Found {len(articles_meta)} articles. Processing...")
            
            for i, meta in enumerate(articles_meta, 1):
                # Skip if already crawled
                if meta['url'] in existing_urls:
                    print(f"  [{i}/{len(articles_meta)}] Skipping (already crawled): {meta['title'][:40]}...")
                    skipped += 1
                    continue
                
                print(f"  [{i}/{len(articles_meta)}] Fetching: {meta['title'][:50]}...")
                
                # Polite delay
                time.sleep(random.uniform(*DELAY_BETWEEN_ARTICLES))
                
                # Fetch full content
                content, pdf_files, pdf_urls = fetch_article_content(session, meta['url'])
                
                if not content and not pdf_files and not pdf_urls:
                     print(f"    ⚠ Failed to fetch content for {meta['url']}, skipping save to allow retry.")
                     continue

                # Build article record
                article = {
                    'url': meta['url'],
                    'title': meta['title'],
                    'date_text': meta['date_text'],
                    'created_at': meta['created_at'],
                    'excerpt': meta['excerpt'],
                    'content': content,
                    'pdf_files': pdf_files,
                    'pdf_urls': pdf_urls,
                    'source': SOURCE_NAME,
                    'category': category_name,
                    'crawled_at': datetime.now().isoformat()
                }
                
                all_articles.append(article)
                existing_urls.add(meta['url'])
                new_articles += 1
                pdf_count += len(pdf_files)
                
                # Save after each article
                save_articles(all_articles)
                
                date_info = f" ({meta['created_at'][:10]})" if meta.get('created_at') else ""
                pdf_info = f" [{len(pdf_files)} PDF(s)]" if pdf_files else ""
                print(f"    ✓ Saved{date_info}{pdf_info}")
        
        # Save state: If we finished this page successfully, next resume should start here (or next page)
        # But safely, let's say we finished this page.
        state[category_slug] = current_page_num
        save_state(state)
        
        page_count += 1
        
        # Check page limit
        if MAX_PAGES and page_count >= MAX_PAGES:
            print(f"\n⚠ Reached page limit ({MAX_PAGES}). Stopping.")
            break
        
        # Move to next page
        if next_url:
            current_url = next_url
            current_page_num += 1
            print(f"\n→ Next page: {current_url}")
            delay = random.uniform(*DELAY_BETWEEN_PAGES)
            print(f"  Waiting {delay:.1f}s before next page...")
            time.sleep(delay)
        else:
            print("\n✓ Reached the last page.")
            # Mark finished?
            current_url = None
    
    return {
        'pages': page_count,
        'new_articles': new_articles,
        'skipped': skipped,
        'pdfs': pdf_count,
        'total': len(all_articles)
    }


def main():
    """Main entry point - crawl specified category."""
    ensure_dirs()
    session = get_session()
    
    # Categories to crawl
    categories = [
        {'name': 'Phân Tích Phân Loại', 'slug': 'phan-tich-phan-loai'},
        {'name': 'Tổng Cục Hải Quan', 'slug': 'tai-lieu-xuat-nhap-khau/tong-cuc-hai-quan'},
        {'name': 'Mã HS Code', 'slug': 'tai-lieu-xuat-nhap-khau/tai-lieu-khac'},
        {'name': 'Những Lưu Ý Khi Xuất Khẩu', 'slug': 'nhung-luu-y-khi-xuat-khau'}
    ]
    
    print("=" * 70)
    print("Camnang XNK-Logistics Crawler - Multi-Category Mode")
    print("=" * 70)
    print(f"• Output: {OUTPUT_DIR}")
    print(f"• PDF folder: {PDF_DIR}")
    print(f"• Delay between articles: {DELAY_BETWEEN_ARTICLES[0]}-{DELAY_BETWEEN_ARTICLES[1]}s")
    print(f"• Delay between pages: {DELAY_BETWEEN_PAGES[0]}-{DELAY_BETWEEN_PAGES[1]}s")
    print(f"• Max pages per category: {'All' if MAX_PAGES is None else MAX_PAGES}")
    print("=" * 70)
    
    total_stats = {'pages': 0, 'new_articles': 0, 'skipped': 0, 'pdfs': 0, 'total': 0}
    
    for cat in categories:
        url = f"{BASE_URL}/{cat['slug']}/"
        print(f"\nCMD: Starting crawl for category '{cat['name']}' at {url}")
        
        cat_stats = crawl_category(session, url, cat['name'], cat['slug'])
        
        # Accumulate stats
        total_stats['pages'] += cat_stats['pages']
        total_stats['new_articles'] += cat_stats['new_articles']
        total_stats['skipped'] += cat_stats['skipped']
        total_stats['pdfs'] += cat_stats['pdfs']
        total_stats['total'] = cat_stats['total']  # This is the total in DB, so just take the latest
        
        print(f"CMD: Finished category '{cat['name']}'")

    print("\n" + "=" * 70)
    print("FULL CRAWL COMPLETE")
    print("=" * 70)
    print(f"• Total Pages crawled: {total_stats['pages']}")
    print(f"• Total New articles: {total_stats['new_articles']}")
    print(f"• Total Skipped: {total_stats['skipped']}")
    print(f"• Total PDFs downloaded: {total_stats['pdfs']}")
    print(f"• Final Article Count: {total_stats['total']}")
    print(f"• Data saved to: {JSON_FILE}")
    print("=" * 70)


if __name__ == "__main__":
    main()
