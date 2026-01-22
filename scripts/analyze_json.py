
import json
from collections import Counter

JSON_PATH = '/Volumes/Personal/Coding/3/websites/camnang/data/articles.json'

def analyze_json():
    try:
        with open(JSON_PATH, 'r') as f:
            articles = json.load(f)
            
        total = len(articles)
        urls = [a.get('url') for a in articles]
        unique_urls = set(urls)
        
        print(f"Total items in JSON: {total}")
        print(f"Unique URLs: {len(unique_urls)}")
        print(f"Duplicates: {total - len(unique_urls)}")
        
        # Show top duplicates
        counts = Counter(urls)
        duplicates = {k: v for k, v in counts.items() if v > 1}
        if duplicates:
            print("\nTop 5 Duplicates:")
            for url, count in list(duplicates.items())[:5]:
                print(f"- {url}: {count} times")
                
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    analyze_json()
