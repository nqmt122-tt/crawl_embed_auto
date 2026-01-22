
import psycopg2
import sys
from typing import List

# Add path to import local modules
sys.path.insert(0, '/Volumes/Personal/Coding/3/processing')
from utils import generate_embedding

# Connect to local DB
conn = psycopg2.connect('postgresql://postgres:localdev123@localhost:5432/vectordb')

def search(query: str, limit: int = 5):
    print(f"\n🔍 Query: '{query}'")
    
    # Generate embedding
    embedding = generate_embedding(query)
    
    # Search
    cursor = conn.cursor()
    cursor.execute("""
        SELECT article_url, chunk_content, (embedding <=> %s::vector) as distance
        FROM chunks
        ORDER BY distance ASC
        LIMIT %s
    """, (embedding, limit))
    
    results = cursor.fetchall()
    
    print(f"   Found {len(results)} results:\n")
    
    for i, row in enumerate(results):
        url = row[0]
        content = row[1][:200].replace('\n', ' ')
        score = 1 - row[2] # Convert distance to similarity
        print(f"   {i+1}. [{score:.4f}] {url}")
        print(f"      {content}...\n")
        
    cursor.close()

if __name__ == "__main__":
    queries = [
        "thủ tục nhập khẩu hàng hóa từ trung quốc",
        "quy trình khai báo hải quan",
        "incoterms 2020 là gì",
        "vận đơn đường biển bill of lading"
    ]
    
    print("="*60)
    print("RAG Retrieval Verification")
    print("="*60)
    
    for q in queries:
        search(q)
        
    conn.close()
