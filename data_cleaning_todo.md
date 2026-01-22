# Data Cleaning To-Do List (RAG Knowledge Base)

**Purpose:** Prepare crawled logistics articles as a knowledge library for AI-powered import/export assistance using RAG.

---

## 1. Standardize Date Formats → ISO 8601

| Source     | Current Format           | Target Format               |
|------------|--------------------------|----------------------------|
| interlink  | `22 Tháng 8 2025`        | `2025-08-22T00:00:00+07:00` |
| vinatrain  | ISO / DD/MM/YYYY         | Already OK / Parse          |
| leanh      | JSON-LD ISO              | Already OK                  |
| hcar/mison | TBD                      | Investigate & standardize   |

### Tasks
- [ ] Audit `created_at` across all sources
- [ ] Create unified date parser → ISO 8601 output
- [ ] Handle missing dates: use `uploaded_at` as fallback
- [ ] Backfill existing records in Supabase

---

## 2. Convert HTML → Plain Text (for RAG)

HTML is noisy for LLM processing. Convert to clean plain text for optimal chunking and embedding.

```python
# Approach
soup.get_text(separator='\n', strip=True)
```

### Tasks
- [ ] Strip all HTML tags → plain text only
- [ ] Normalize whitespace (collapse multiple newlines/spaces)
- [ ] Remove HTML entities (`&nbsp;`, `&amp;`, etc.)
- [ ] Store as new column `content_text` (keep original `content` as backup)

---

## 3. Remove Promotional Content

Training websites mix educational content with course marketing. RAG should only retrieve knowledge, not ads.

### Patterns to Remove

| Type               | Vietnamese Keywords/Patterns                          |
|--------------------|-------------------------------------------------------|
| Course signup      | `đăng ký`, `gọi ngay`, `liên hệ tư vấn`, `inbox`      |
| Pricing            | `học phí`, `giảm giá`, `khuyến mãi`, `VNĐ`, `triệu`   |
| Contact info       | Phone: `0[0-9]{9,10}`, Zalo, Facebook, email          |
| CTA                | `xem thêm khóa học`, `nhấn vào đây`, `đăng ký ngay`   |
| Branding           | Company names in promotional context                  |

### Tasks
- [ ] Build promotional keyword list
- [ ] Detect phone numbers with regex: `0[0-9]{9,10}`
- [ ] Remove paragraphs with 3+ promotional keywords
- [ ] Remove entire blocks: registration forms, contact sections
- [ ] Validate: spot-check 20 articles before/after

---

## Implementation Plan

| Step | Task                          | Output Column      |
|------|-------------------------------|--------------------|
| 1    | Standardize dates             | `created_at` (ISO) |
| 2    | HTML → Plain text             | `content_text`     |
| 3    | Remove promotions             | `content_clean`    |

### Suggested Script: `data_cleaner.py`
```python
def clean_for_rag(html_content):
    # 1. HTML → Text
    text = soup.get_text(separator='\n', strip=True)
    # 2. Remove promotional paragraphs
    text = remove_promotions(text)
    # 3. Normalize whitespace
    text = normalize_whitespace(text)
    return text
```

---

## Notes
- Keep original `content` column as backup
- New clean column: `content_clean` for RAG retrieval
- Date filter useful for: "recent regulations", "2024 updates", etc.
