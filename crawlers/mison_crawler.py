import requests
from bs4 import BeautifulSoup
import time
import random
import re
from supabase import create_client, Client
from datetime import datetime
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from config import SUPABASE_URL, SUPABASE_KEY, TABLE_NAME

# Configuration
START_URL = 'https://misontrans.com/chuyen-muc/blog-kien-thuc/'
USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
DELAY_BETWEEN_ARTICLES = (2, 4)  # Polite delay between article fetches
DELAY_BETWEEN_PAGES = (3, 5)  # Longer delay between category pages
MAX_PAGES = None  # Set to 2 for testing, None for all pages
REQUEST_TIMEOUT = 30
SOURCE_NAME = 'mison'  # Source identifier

# English month mapping (for list page badge dates)
ENGLISH_MONTHS = {
    'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4,
    'May': 5, 'Jun': 6, 'Jul': 7, 'Aug': 8,
    'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12
}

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
    session.headers.update({'User-Agent': USER_AGENT})
    return session

def get_supabase_client() -> Client:
    """Create and return a Supabase client"""
    return create_client(SUPABASE_URL, SUPABASE_KEY)

def clean_content(html_content):
    """Cleans up the HTML content by removing media and unwanted attributes."""
    if not html_content:
        return ""
    
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Remove all media elements
    for media in soup.find_all(['img', 'video', 'iframe', 'audio', 'source', 'picture', 'figure', 'figcaption']):
        media.decompose()
    
    # Remove table of contents and unwanted elements
    for unwanted in soup.select('#ftwp-container-outer, .share-icons, .post-meta, .title, .video-container, .related-posts'):
        unwanted.decompose()
    
    # List of attributes to remove
    attrs_to_remove = ['data-start', 'data-end', 'style', 'class', 'id', 'data-id', 'data-slug',
                       'srcset', 'sizes', 'loading', 'decoding', 'width', 'height', 'alt']
    
    for tag in soup.find_all(True):
        for attr in list(tag.attrs.keys()):
            if attr in attrs_to_remove or attr.startswith('data-'):
                del tag.attrs[attr]
        
        if tag.name == 'span' and not tag.attrs:
            tag.unwrap()
            
    return str(soup)

def parse_badge_date(day_str, month_str):
    """
    Parse date from badge elements (e.g., day='12', month='Jan').
    Returns (iso_date_string, source_type) or (None, None)
    """
    if not day_str or not month_str:
        return None, None
    
    try:
        day = int(day_str.strip())
        month = ENGLISH_MONTHS.get(month_str.strip())
        if month:
            # Use current year as badge doesn't include year
            year = datetime.now().year
            dt = datetime(year, month, day)
            return dt.isoformat(), 'listing_page_badge'
    except:
        pass
    
    return None, None

def extract_meta_date(soup):
    """
    Extract date from article page meta tag (article:published_time).
    Returns (iso_date_string, source_type) or (None, None)
    """
    meta_tag = soup.select_one('meta[property="article:published_time"]')
    if meta_tag:
        content = meta_tag.get('content')
        if content:
            try:
                # Parse ISO format: 2026-01-10T01:22:11+00:00
                dt = datetime.fromisoformat(content.replace('Z', '+00:00'))
                return dt.isoformat(), 'meta_published_time'
            except:
                pass
    return None, None

def fetch_content(session, url, existing_date=None, existing_source=None):
    """Fetches the article content from the URL. Also extracts full date from meta tag."""
    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extract date from meta tag (more accurate than badge)
        meta_date, date_source = extract_meta_date(soup)
        
        # Use meta date if available, otherwise keep existing
        final_date = meta_date if meta_date else existing_date
        final_source = date_source if meta_date else existing_source
        
        # Extract content
        content_div = soup.select_one('.entry-content.single-page')
        
        raw_content = ""
        if content_div:
            raw_content = str(content_div)
        else:
            main_content = soup.select_one('#content')
            raw_content = str(main_content) if main_content else ""
            
        return clean_content(raw_content), final_date, final_source

    except Exception as e:
        print(f"  ✗ Error fetching {url}: {e}")
        return "", existing_date, existing_source

def save_article(supabase: Client, article):
    """Saves a single article to Supabase."""
    try:
        article['uploaded_at'] = datetime.now().isoformat()
        article['source'] = SOURCE_NAME
        result = supabase.table(TABLE_NAME).upsert(article).execute()
        return True
    except Exception as e:
        print(f"  ✗ Error saving {article['url']}: {e}")
        return False

def parse_category_page(session, url):
    """Parses a category page URL to extract article metadata and the next page URL."""
    print(f"\n📄 Crawling category page: {url}")
    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        articles = []
        post_items = soup.select('.col.post-item')

        for item in post_items:
            try:
                link_tag = item.select_one('a.plain')
                if not link_tag: 
                    continue
                
                article_url = link_tag.get('href')
                
                title_tag = item.select_one('.post-title')
                title = title_tag.get_text(strip=True) if title_tag else "No Title"

                # Extract date from badge (day + month)
                day_tag = item.select_one('.post-date-day')
                month_tag = item.select_one('.post-date-month')
                day = day_tag.get_text(strip=True) if day_tag else ""
                month = month_tag.get_text(strip=True) if month_tag else ""
                
                # Parse to ISO format
                created_at, date_source = parse_badge_date(day, month)

                excerpt_tag = item.select_one('.from_the_blog_excerpt')
                excerpt = excerpt_tag.get_text(strip=True) if excerpt_tag else ""

                articles.append({
                    'url': article_url,
                    'title': title,
                    'date': f"{day} {month}",  # Keep original text
                    'created_at': created_at,  # ISO datetime
                    'date_source': date_source,
                    'excerpt': excerpt,
                    'thumbnail': ""  # Skip media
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

def process_article(session, supabase: Client, meta, index, total):
    """Fetch content and save article - one at a time to be polite."""
    print(f"  [{index}/{total}] Fetching: {meta['title'][:50]}...")
    
    # Polite delay before each request
    time.sleep(random.uniform(*DELAY_BETWEEN_ARTICLES))
    
    content, final_date, final_source = fetch_content(
        session, meta['url'], 
        meta.get('created_at'), meta.get('date_source')
    )
    
    if content:
        meta['content'] = content
        meta['created_at'] = final_date
        meta['date_source'] = final_source
        
        if save_article(supabase, meta):
            date_info = f" (date: {meta['created_at'][:10]})" if meta.get('created_at') else " (no date)"
            print(f"  [{index}/{total}] ✓ Saved{date_info}")
            return True
    return False

def main():
    session = get_session()
    supabase = get_supabase_client()
    print("=" * 60)
    print("Mison Trans Crawler - With Date Parsing")
    print("=" * 60)
    print(f"• Target: {START_URL}")
    print(f"• Source: {SOURCE_NAME}")
    print(f"• Delay between articles: {DELAY_BETWEEN_ARTICLES[0]}-{DELAY_BETWEEN_ARTICLES[1]}s")
    print(f"• Delay between pages: {DELAY_BETWEEN_PAGES[0]}-{DELAY_BETWEEN_PAGES[1]}s")
    print(f"• Max pages: {'All' if MAX_PAGES is None else MAX_PAGES}")
    print("=" * 60)
    
    current_url = START_URL
    page_count = 0
    total_articles = 0
    failed_articles = 0
    articles_with_dates = 0
    
    while current_url:
        articles_meta, next_url = parse_category_page(session, current_url)
        
        if not articles_meta:
            print("  No articles found on this page.")
        else:
            print(f"  Found {len(articles_meta)} articles. Processing sequentially...")
            
            for i, meta in enumerate(articles_meta, 1):
                if process_article(session, supabase, meta, i, len(articles_meta)):
                    total_articles += 1
                    if meta.get('created_at'):
                        articles_with_dates += 1
                else:
                    failed_articles += 1
        
        page_count += 1
        
        if MAX_PAGES and page_count >= MAX_PAGES:
            print(f"\n⚠ Reached page limit ({MAX_PAGES}). Stopping.")
            current_url = None
        elif next_url:
            current_url = next_url
            print(f"\n→ Next page: {current_url}")
            delay = random.uniform(*DELAY_BETWEEN_PAGES)
            print(f"  Waiting {delay:.1f}s before next page...")
            time.sleep(delay)
        else:
            print("\n✓ Reached the last page.")
            current_url = None

    print("\n" + "=" * 60)
    print("CRAWL COMPLETE")
    print("=" * 60)
    print(f"• Source: {SOURCE_NAME}")
    print(f"• Pages crawled: {page_count}")
    print(f"• Articles saved: {total_articles}")
    print(f"• Articles with dates: {articles_with_dates}")
    print(f"• Articles failed: {failed_articles}")
    print("=" * 60)

if __name__ == "__main__":
    main()
