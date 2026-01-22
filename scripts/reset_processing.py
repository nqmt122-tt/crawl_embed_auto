
import psycopg2
from supabase import create_client
import os

# Supabase config
SUPABASE_URL = 'https://tkvngpsidvafiwjiekpw.supabase.co'
SUPABASE_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InRrdm5ncHNpZHZhZml3amlla3B3Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjgwOTU0MDksImV4cCI6MjA4MzY3MTQwOX0.v1MVb2xxA_sd9HO2WfUPRPYV28cxLIzF1So30UP-4YA'

PHASE1_SOURCES = ['leanh', 'vinatrain', 'interlink', 'mison', 'hcar']

def reset_phase1():
    print("WARNING: This will reset processing status and delete chunks for Phase 1 sources.")
    print(f"Sources: {PHASE1_SOURCES}")
    confirm = input("Type 'yes' to proceed: ")
    if confirm != 'yes':
        print("Aborted.")
        return

    # 1. Connect to local pgvector
    try:
        conn = psycopg2.connect('postgresql://postgres:localdev123@localhost:5432/vectordb')
        cursor = conn.cursor()
        
        # Delete chunks for these sources
        # We need to filter by URL pattern or fetch URLs first. 
        # Fetching URLs from Supabase is safer.
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
        
        print("Fetching URLs to reset...")
        response = supabase.table('articles').select('url').in_('source', PHASE1_SOURCES).execute()
        urls = [row['url'] for row in response.data]
        print(f"Found {len(urls)} articles.")
        
        if not urls:
            print("No articles found.")
            return

        print("Deleting chunks from pgvector...")
        # Batch delete to avoid massive query
        batch_size = 100
        for i in range(0, len(urls), batch_size):
            batch_urls = tuple(urls[i:i+batch_size])
            cursor.execute("DELETE FROM chunks WHERE article_url IN %s", (batch_urls,))
            conn.commit()
            print(f"  Deleted batch {i}-{i+len(batch_urls)}")
            
        print("✅ Chunks deleted.")
        conn.close()

        # 2. Reset Supabase status
        print("Resetting Supabase status...")
        # Supabase-py doesn't support massive updates well with In filter, usually limit is high enough
        # But let's do it by source to be safe
        for source in PHASE1_SOURCES:
            supabase.table('articles').update({
                'processed_at': None,
                'content_clean': None,
                'word_count': None,
                'date_iso': None
            }).eq('source', source).execute()
            print(f"  Reset source: {source}")
            
        print("✅ Supabase reset complete.")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    reset_phase1()
