
import psycopg2
import sys
sys.path.insert(0, "/Volumes/Personal/Coding/3/processing")
from utils import generate_embedding

conn = psycopg2.connect("postgresql://postgres:localdev123@localhost:5432/vectordb")

def search(query, limit=5):
    print(f"
🔍 Query: '{query}'")
    embedding = generate_embedding(query)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT article_url, chunk_content, (embedding <=> %s::vector) as distance
        FROM chunks
        ORDER BY distance ASC
        LIMIT %s
    """, (embedding, limit))
    
    results = cursor.fetchall()
    print(f"   Found {len(results)} results:
")
    for i, row in enumerate(results):
        score = 1 - row[2]
        print(f"   {i+1}. [{score:.4f}] {row[0]}")
        print(f"      {row[1][:250].replace(chr(10), ' ')}...
")

search("Luồng Xanh Luồng Đỏ")
