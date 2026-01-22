"""
HCAR Crawler - Crawls articles from hcargovn.com/vi/blog/categories/thu-tuc-hai-quan
Uses Playwright for infinite scroll handling on Wix website
Inserts directly into Supabase with source='hcar'
"""
import asyncio
import re
from datetime import datetime
from typing import Optional, List
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from supabase import create_client, Client
from config import SUPABASE_URL, SUPABASE_KEY, TABLE_NAME

# Configuration
START_URL = 'https://www.hcargovn.com/vi/blog/categories/thu-tuc-hai-quan'
MAX_ARTICLES = None  # Set to a number for testing, None for all
SCROLL_WAIT_MS = 2000  # Wait time after each scroll
MAX_SCROLL_ATTEMPTS = 20  # Maximum scroll attempts to prevent infinite loop
SOURCE_NAME = 'hcar'


def get_supabase_client() -> Client:
    """Create and return a Supabase client"""
    return create_client(SUPABASE_URL, SUPABASE_KEY)


def parse_vietnamese_date(date_str: str) -> Optional[str]:
    """
    Parse Vietnamese date format like '14 thg 10, 2025' to ISO format.
    Returns None if parsing fails.
    """
    if not date_str:
        return None
    
    # Pattern: day thg month, year (e.g., "14 thg 10, 2025")
    match = re.search(r'(\d{1,2})\s*thg\s*(\d{1,2}),?\s*(\d{4})', date_str)
    if match:
        day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
        try:
            dt = datetime(year, month, day)
            return dt.isoformat()
        except ValueError:
            return None
    return None


def clean_content(html_content: str) -> str:
    """Cleans up the HTML content by removing media and unwanted attributes."""
    if not html_content:
        return ""
    
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Remove all media elements
    for media in soup.find_all(['img', 'video', 'iframe', 'audio', 'source', 'picture', 'figure', 'figcaption', 'svg']):
        media.decompose()
    
    # Remove scripts and styles
    for tag in soup.find_all(['script', 'style', 'noscript']):
        tag.decompose()
    
    # List of attributes to remove
    attrs_to_remove = ['style', 'class', 'id', 'srcset', 'sizes', 'loading', 
                       'decoding', 'width', 'height', 'alt', 'role', 'aria-label']
    
    for tag in soup.find_all(True):
        for attr in list(tag.attrs.keys()):
            if attr in attrs_to_remove or attr.startswith('data-'):
                del tag.attrs[attr]
        
        # Unwrap empty spans
        if tag.name == 'span' and not tag.attrs:
            tag.unwrap()
    
    return str(soup)


async def scroll_until_complete(page) -> int:
    """
    Scroll to bottom until no new articles load.
    Returns the total number of articles found.
    """
    last_count = 0
    scroll_attempts = 0
    
    while scroll_attempts < MAX_SCROLL_ATTEMPTS:
        # Get current article count
        current_count = await page.evaluate('''
            () => {
                const links = document.querySelectorAll('a[href*="/post/"]');
                return new Set(Array.from(links).map(a => a.href)).size;
            }
        ''')
        
        if current_count == last_count:
            # No new articles loaded, we're done
            print(f"  ✓ No new articles after scroll. Total: {current_count}")
            break
        
        print(f"  → Scroll {scroll_attempts + 1}: Found {current_count} articles (was {last_count})")
        last_count = current_count
        
        # Scroll to bottom
        await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
        await page.wait_for_timeout(SCROLL_WAIT_MS)
        scroll_attempts += 1
    
    return last_count


async def extract_article_urls(page) -> List[dict]:
    """
    Extract all article URLs and metadata from the loaded page.
    """
    articles = await page.evaluate('''
        () => {
            const results = [];
            const seenUrls = new Set();
            
            // Find all post links
            const links = document.querySelectorAll('a[href*="/post/"]');
            
            links.forEach(link => {
                const url = link.href;
                if (seenUrls.has(url)) return;
                seenUrls.add(url);
                
                // Find parent container with title (h2)
                let container = link.closest('li, article, div');
                while (container && !container.querySelector('h2')) {
                    container = container.parentElement;
                }
                
                if (!container) {
                    container = link.parentElement.parentElement;
                }
                
                // Extract title
                const titleEl = container?.querySelector('h2');
                const title = titleEl?.innerText?.trim() || 'No Title';
                
                // Extract date (Vietnamese format: "14 thg 10, 2025")
                let dateText = '';
                const textContent = container?.innerText || '';
                const dateMatch = textContent.match(/\\d{1,2}\\s*thg\\s*\\d{1,2},?\\s*\\d{4}/);
                if (dateMatch) {
                    dateText = dateMatch[0];
                }
                
                // Extract excerpt (remaining text after title and date)
                let excerpt = '';
                const allText = container?.innerText?.replace(title, '')?.replace(dateText, '')?.trim() || '';
                if (allText.length > 20) {
                    excerpt = allText.substring(0, 300);
                }
                
                results.push({
                    url: url,
                    title: title,
                    date_text: dateText,
                    excerpt: excerpt
                });
            });
            
            return results;
        }
    ''')
    
    return articles


async def fetch_article_content(page, url: str) -> tuple:
    """
    Navigate to an article page and extract the main content and date.
    Returns (content, date_text) tuple.
    """
    try:
        # Use domcontentloaded instead of networkidle - Wix sites never stop loading
        await page.goto(url, wait_until='domcontentloaded', timeout=30000)
        await page.wait_for_timeout(3000)  # Extra wait for Wix JS to render content
        
        # Extract date from article page using data-hook="time-ago"
        date_text = await page.evaluate('''
            () => {
                const dateEl = document.querySelector('[data-hook="time-ago"]');
                return dateEl ? dateEl.innerText.trim() : '';
            }
        ''')
        
        # Try to find the main content area
        content = await page.evaluate('''
            () => {
                // Wix often puts content in specific containers
                const selectors = [
                    '[data-hook="post-content"]',
                    '.post-content',
                    'article',
                    '[role="main"]',
                    '.wixui-rich-text'
                ];
                
                for (const selector of selectors) {
                    const el = document.querySelector(selector);
                    if (el && el.innerText.length > 100) {
                        return el.innerHTML;
                    }
                }
                
                // Fallback: get body content
                return document.body.innerHTML;
            }
        ''')
        
        return clean_content(content), date_text
    
    except Exception as e:
        print(f"  ✗ Error fetching {url}: {e}")
        return "", ""


def save_article(supabase: Client, article: dict) -> bool:
    """Saves a single article to Supabase."""
    try:
        article['uploaded_at'] = datetime.now().isoformat()
        article['source'] = SOURCE_NAME
        result = supabase.table(TABLE_NAME).upsert(article).execute()
        return True
    except Exception as e:
        print(f"  ✗ Error saving {article['url']}: {e}")
        return False


async def main():
    print("=" * 60)
    print("HCAR Crawler - Playwright Infinite Scroll")
    print("=" * 60)
    print(f"• Target: {START_URL}")
    print(f"• Source: {SOURCE_NAME}")
    print(f"• Max articles: {'All' if MAX_ARTICLES is None else MAX_ARTICLES}")
    print("=" * 60)
    
    supabase = get_supabase_client()
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': 1280, 'height': 800},
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        )
        page = await context.new_page()
        
        # Step 1: Load listing page and scroll to get all articles
        print(f"\n📄 Loading listing page: {START_URL}")
        # Use domcontentloaded - Wix sites never reach networkidle
        await page.goto(START_URL, wait_until='domcontentloaded', timeout=60000)
        await page.wait_for_timeout(3000)  # Wait for Wix to render
        
        print("\n🔄 Scrolling to load all articles...")
        total_count = await scroll_until_complete(page)
        
        # Step 2: Extract article metadata
        print(f"\n📋 Extracting article metadata...")
        articles = await extract_article_urls(page)
        print(f"  Found {len(articles)} unique articles")
        
        # Limit if MAX_ARTICLES is set
        if MAX_ARTICLES and len(articles) > MAX_ARTICLES:
            articles = articles[:MAX_ARTICLES]
            print(f"  Limited to first {MAX_ARTICLES} articles for testing")
        
        # Step 3: Fetch content for each article
        print(f"\n📥 Fetching article content...")
        saved_count = 0
        failed_count = 0
        
        for i, article in enumerate(articles, 1):
            print(f"  [{i}/{len(articles)}] {article['title'][:50]}...")
            
            # Fetch content and date from article page
            content, date_text = await fetch_article_content(page, article['url'])
            
            # Parse date from article page (more reliable than listing page)
            created_at = parse_vietnamese_date(date_text)
            
            if content:
                db_article = {
                    'url': article['url'],
                    'title': article['title'],
                    'excerpt': article['excerpt'],
                    'content': content,
                    'created_at': created_at,
                    'thumbnail': ''
                }
                
                if save_article(supabase, db_article):
                    date_info = f" (date: {created_at[:10]})" if created_at else " (no date)"
                    print(f"  ✓ Saved{date_info}")
                    saved_count += 1
                else:
                    failed_count += 1
            else:
                print(f"  ✗ No content extracted")
                failed_count += 1
            
            # Small delay between articles
            await page.wait_for_timeout(500)
        
        await browser.close()
    
    print("\n" + "=" * 60)
    print("CRAWL COMPLETE")
    print("=" * 60)
    print(f"• Source: {SOURCE_NAME}")
    print(f"• Articles saved: {saved_count}")
    print(f"• Articles failed: {failed_count}")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
