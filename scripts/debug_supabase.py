
from supabase import create_client
import sys
import datetime

# Supabase connection
SUPABASE_URL = 'https://tkvngpsidvafiwjiekpw.supabase.co'
SUPABASE_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InRrdm5ncHNpZHZhZml3amlla3B3Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjgwOTU0MDksImV4cCI6MjA4MzY3MTQwOX0.v1MVb2xxA_sd9HO2WfUPRPYV28cxLIzF1So30UP-4YA'
TABLE_NAME = 'articles'

def debug_supabase():
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    
    # 1. Try to fetch one row to see structure
    print("Fetching one row...")
    try:
        response = supabase.table(TABLE_NAME).select("*").limit(1).execute()
        print("Success! Row keys:", response.data[0].keys() if response.data else "No data")
    except Exception as e:
        print(f"Fetch failed: {e}")

    # 2. Try to insert a dummy record
    print("\nAttempting insert...")
    data = {
        'url': 'https://example.com/test-debug',
        'title': 'Test Article',
        'excerpt': 'Test excerpt',
        'content': 'Test content',
        'created_at': datetime.datetime.now().isoformat(),
        'thumbnail': '',
        'source': 'debug',
        'uploaded_at': datetime.datetime.now().isoformat(),
    }
    
    try:
        result = supabase.table(TABLE_NAME).upsert(data, on_conflict='url').execute()
        print("Insert success!", result.data)
    except Exception as e:
        print(f"Insert failed: {e}")
        # Try to print more details inside exception if available
        if hasattr(e, 'details'):
            print(f"Details: {e.details}")
        if hasattr(e, 'code'):
            print(f"Code: {e.code}")
        if hasattr(e, 'message'):
            print(f"Message: {e.message}")

if __name__ == "__main__":
    debug_supabase()
