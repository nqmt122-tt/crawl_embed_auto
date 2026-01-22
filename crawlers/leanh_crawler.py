"""
Leanh Crawler - Crawls articles from xuatnhapkhauleanh.edu.vn
Extracts: title, excerpt, content, created_at (from JSON-LD)
Inserts directly into Supabase with source='leanh'
"""
import requests
from bs4 import BeautifulSoup
import time
import random
import re
import json
from supabase import create_client, Client
from datetime import datetime
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from config import SUPABASE_URL, SUPABASE_KEY, TABLE_NAME

# Configuration
START_URL = 'https://xuatnhapkhauleanh.edu.vn/tu-van-xuat-nhap-khau'
USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
DELAY_BETWEEN_ARTICLES = (2, 4)  # Polite delay between article fetches
DELAY_BETWEEN_PAGES = (3, 5)  # Longer delay between category pages
MAX_PAGES = None  # Set to None for all pages, or a number for testing
REQUEST_TIMEOUT = 30
SOURCE_NAME = 'leanh'  # Source identifier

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
    
    # Remove unwanted elements
    for unwanted in soup.select('.share, .fb-comments, .comment-leanh, .post_related, .sub_categorie, .register-course'):
        unwanted.decompose()
    
    # Remove table of contents
    for toc in soup.select('.sudo-toc'):
        toc.decompose()
    
    # List of attributes to remove
    attrs_to_remove = ['style', 'class', 'id', 'data-id', 'data-slug',
                       'srcset', 'sizes', 'loading', 'decoding', 'width', 'height', 'alt']
    
    for tag in soup.find_all(True):
        for attr in list(tag.attrs.keys()):
            if attr in attrs_to_remove or attr.startswith('data-'):
                del tag.attrs[attr]
        
        if tag.name == 'span' and not tag.attrs:
            tag.unwrap()
            
    return str(soup)

def parse_date_from_jsonld(soup):
    """Extract datePublished from JSON-LD script."""
    scripts = soup.find_all('script', type='application/ld+json')
    for script in scripts:
        try:
            data = json.loads(script.string)
            # Handle array format
            if isinstance(data, list):
                for item in data:
                    if item.get('@type') == 'NewsArticle' and 'datePublished' in item:
                        return item['datePublished'], 'json_ld'
            # Handle object format
            elif isinstance(data, dict):
                if data.get('@type') == 'NewsArticle' and 'datePublished' in data:
                    return data['datePublished'], 'json_ld'
        except:
            continue
    return None, None

def fetch_content(session, url):
    """Fetches the article content and date from the URL."""
    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extract date from JSON-LD
        created_at, date_source = parse_date_from_jsonld(soup)
        
        # Extract content
        content_div = soup.select_one('.content-detail.css-content')
        raw_content = str(content_div) if content_div else ""
            
        return clean_content(raw_content), created_at, date_source

    except Exception as e:
        print(f"  ✗ Error fetching {url}: {e}")
        return "", None, None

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
        items = soup.select('article.item')

        for item in items:
            try:
                # Get link from infomation section
                info = item.select_one('.infomation')
                if not info:
                    continue
                    
                link_tag = info.select_one('a')
                if not link_tag:
                    continue
                
                article_url = link_tag.get('href')
                # Make absolute URL
                if article_url and article_url.startswith('/'):
                    article_url = 'https://xuatnhapkhauleanh.edu.vn' + article_url
                
                title_tag = info.select_one('h3')
                title = title_tag.get_text(strip=True) if title_tag else "No Title"

                excerpt_tag = item.select_one('.intro p')
                excerpt = excerpt_tag.get_text(strip=True) if excerpt_tag else ""

                articles.append({
                    'url': article_url,
                    'title': title,
                    'date': '',  # Will be filled from article page
                    'excerpt': excerpt,
                    'thumbnail': ""  # Skip media
                })
            except Exception as e:
                print(f"  ✗ Error parsing item: {e}")

        # Find next page link - look for rel="next" or page number after current
        next_url = None
        pagination = soup.select_one('.pagination')
        if pagination:
            next_link = pagination.select_one('a[rel="next"]')
            if next_link:
                next_url = next_link.get('href')
                # Make absolute URL
                if next_url and not next_url.startswith('http'):
                    next_url = 'https://xuatnhapkhauleanh.edu.vn' + next_url

        return articles, next_url

    except Exception as e:
        print(f"  ✗ Error parsing category page {url}: {e}")
        return [], None

def process_article(session, supabase: Client, meta, index, total):
    """Fetch content and save article - one at a time to be polite."""
    print(f"  [{index}/{total}] Fetching: {meta['title'][:50]}...")
    
    # Polite delay before each request
    time.sleep(random.uniform(*DELAY_BETWEEN_ARTICLES))
    
    content, created_at, date_source = fetch_content(session, meta['url'])
    if content:
        meta['content'] = content
        meta['created_at'] = created_at
        meta['date_source'] = date_source
        if save_article(supabase, meta):
            date_info = f" (date: {created_at[:10]})" if created_at else " (no date)"
            print(f"  [{index}/{total}] ✓ Saved{date_info}")
            return True, created_at is not None
    return False, False

def main():
    session = get_session()
    supabase = get_supabase_client()
    print("=" * 60)
    print("Leanh Crawler - xuatnhapkhauleanh.edu.vn")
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
                success, has_date = process_article(session, supabase, meta, i, len(articles_meta))
                if success:
                    total_articles += 1
                    if has_date:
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
