# Data Directory

This directory should contain your JSONL knowledge base files.

## Required Files

Place the following JSONL files here:

1. **General_Yoga_Questions_fixed.jsonl** - General yoga Q&A
2. **Mann-ki-Baat.jsonl** - PM Modi's Mann ki Baat speeches
3. **Which-asanas-build-strength-and-flexibility.jsonl** - Asana information
4. **Which-texts-are-the-foundational-work-on-yoga-philosophy.jsonl** - Yoga texts
5. **Yoga_Sutas_of_Patanjali.jsonl** - Patanjali Yoga Sutras

## JSONL Format

Each line should be a JSON object with the following structure:

### Format Option 1 (Preferred):
```json
{
  "id": "unique_id",
  "source": "source_name",
  "question": "What is yoga?",
  "answer": "Yoga is...",
  "reference": "http://example.com/reference"
}
```

### Format Option 2 (Also Supported):
```json
{
  "Id": "unique_id",
  "Questions": "What is meditation?",
  "Answer": "Meditation is...",
  "References": "http://example.com/ref"
}
```

### Format Option 3 (Sutras):
```json
{
  "id": "sutra_1",
  "Sutra": "अथ योगानुशासनम्",
  "Explanation": "Now begins the instruction of yoga",
  "reference_link": "http://example.com/sutra1"
}
```

## Normalization

The `rag_engine.py` automatically normalizes all these formats to:
```python
{
    "id": "...",
    "source": "...",
    "question": "...",
    "answer": "...",
    "reference": "..."
}
```

## File Size Recommendations

- Keep each file under 50MB for optimal performance
- Typical size: 1000-5000 entries per file
- Vector indexing time: ~1 second per 1000 entries

## Adding New Knowledge Bases

To add a new knowledge base:

1. **Create JSONL file**: Follow one of the formats above
2. **Edit `rag_engine.py`**:
   ```python
   DATA_FILES = {
       "general_yoga": "data/General_Yoga_Questions_fixed.jsonl",
       # ... existing files ...
       "new_category": "data/your_new_file.jsonl"  # Add this
   }
   ```
3. **Update router prompt** in `rag_engine.py`:
   ```python
   "Choose exactly ONE label from this list:\n"
   "- general_yoga\n"
   # ... existing categories ...
   "- new_category\n"  # Add this
   ```

## Testing Your Data

After adding files, test with:

```python
from rag_engine import RAGEngine

engine = RAGEngine()
print(f"Loaded stores: {list(engine.vector_stores.keys())}")
print(f"Total entries: {sum(vs.ntotal for vs in engine.vector_stores.values())}")
```

## Data Not Included

This repository does **not** include the actual data files due to:
- Licensing restrictions
- File size limitations
- Privacy considerations

You must provide your own JSONL files or contact the original data providers.
