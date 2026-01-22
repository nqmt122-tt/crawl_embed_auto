import sys
import os
import camnang_crawler # Import the module to patch globals

# Add current directory to path so we can import camnang_crawler
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from camnang_crawler import crawl_category, get_session, ensure_dirs, BASE_URL

def main():
    print("🚀 STARTING DATA RECOVERY (TURBO MODE) for 'Phân Tích Phân Loại'...")
    
    # Monkeypatch for speed
    print("⚡️ Applied turbo settings: Delays reduced to 0.1s-0.5s")
    camnang_crawler.DELAY_BETWEEN_ARTICLES = (0.1, 0.3)
    camnang_crawler.DELAY_BETWEEN_PAGES = (0.5, 1.0)
    
    ensure_dirs()
    session = get_session()
    
    # Specific category requested by user
    cat = {'name': 'Phân Tích Phân Loại', 'slug': 'phan-tich-phan-loai'}
    url = f"{BASE_URL}/{cat['slug']}/"
    
    print(f"Target URL: {url}")
    
    stats = crawl_category(session, url, cat['name'], cat['slug'])
    
    print("\n✅ RECOVERY FINISHED")
    print(f"Pages: {stats['pages']}")
    print(f"Articles: {stats['new_articles']}")
    print(f"PDFs: {stats['pdfs']}")

if __name__ == "__main__":
    main()
