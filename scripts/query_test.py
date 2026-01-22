
import psycopg2
import sys
sys.path.insert(0, "/Volumes/Personal/Coding/3/processing")
from utils import generate_embedding

try:
    conn = psycopg2.connect("postgresql://postgres:localdev123@localhost:5432/vectordb")
except:
    print("❌ Could not connect to DB")
    sys.exit(1)

def search(query, limit=5):
    print(f"\n🔍 Query: '{query}'")
    embedding = generate_embedding(query)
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
        score = 1 - row[2]
        print(f"   {i+1}. [{score:.4f}] {row[0]}")
        # Clean newlines for display
        content = row[1][:300].replace('\n', ' ')
        print(f"      {content}...\n")

if __name__ == "__main__":
    query = sys.argv[1] if len(sys.argv) > 1 else "Luồng Xanh Luồng Đỏ"
    search(query)
