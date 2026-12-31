# 🚀 Quick Start Guide - 5 Minutes to Running

Get your Yoga RAG Chatbot running in 5 minutes!

---

## Prerequisites Check

```bash
# Check Python version (need 3.10+)
python --version

# Check Docker (if using containers)
docker --version
docker-compose --version

# Check GPU (optional but recommended)
nvidia-smi
```

---

## Option 1: Docker (Recommended) - 3 Steps

### Step 1: Prepare Your Files (2 minutes)
```bash
# Navigate to the project directory
cd yoga_rag_app

# Create necessary directories
mkdir -p data logs huggingface_cache

# Place your JSONL data files in data/
# (See data/README.md for format details)
```

### Step 2: Start Services (1 minute)
```bash
# Build and start everything
docker-compose up -d

# Check status
docker-compose ps

# Wait for models to load (first time ~5-10 minutes)
docker-compose logs -f app
```

### Step 3: Test (30 seconds)
```bash
# Test with client
python client.py

# Or test with curl
curl -X POST http://localhost:8006/chat/ \
  -F "input=What is yoga?" \
  -F "session_id=test-123" \
  -F "lang=English"
```

**✅ Done! Your chatbot is running!**

---

## Option 2: Local Development (Without Docker)

### Step 1: Setup Environment (3 minutes)
```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Prepare data
mkdir -p data logs
# Copy your JSONL files to data/
```

### Step 2: Start MongoDB (1 minute)
```bash
# Option A: Docker MongoDB
docker run -d -p 27017:27017 --name yoga-mongodb \
  mongodb/mongodb-community-server:7.0

# Option B: Local MongoDB
# (Ensure MongoDB is running on localhost:27017)
```

### Step 3: Run Application (30 seconds)
```bash
# Start API server
uvicorn main:app --host 0.0.0.0 --port 8006 --reload

# In another terminal, test
python client.py
```

**✅ Done! Your chatbot is running!**

---

## First Conversation

### Using the Interactive Client

```bash
$ python client.py

🧘 YOGA RAG CHATBOT - Interactive Client
======================================================================

✓ Connected to API (Status: healthy)
✓ Session ID: 550e8400-e29b-41d4-a716-446655440000

🙋 You: What is yoga?

⏳ Thinking...

🧘 Assistant: Yoga is an ancient practice that originated in India...

✅ [RAG] general_yoga | Similarity: 0.782

🙋 You: What are its benefits?

🧘 Assistant: Building on what we discussed, yoga offers numerous benefits...

✅ [RAG] general_yoga | Similarity: 0.756
```

### Using curl

```bash
# First question
curl -X POST http://localhost:8006/chat/ \
  -F "input=What is pranayama?" \
  -F "session_id=my-session" \
  -F "lang=English"

# Follow-up question (same session!)
curl -X POST http://localhost:8006/chat/ \
  -F "input=How do I practice it?" \
  -F "session_id=my-session" \
  -F "lang=English"
```

### Using Python

```python
import requests
import uuid

session_id = str(uuid.uuid4())
api_url = "http://localhost:8006/chat/"

def ask(question):
    response = requests.post(api_url, data={
        "input": question,
        "session_id": session_id,
        "lang": "English"
    })
    return response.json()

# Multi-turn conversation
print(ask("What is yoga?")["response"])
print(ask("What are its benefits?")["response"])
print(ask("How do I start?")["response"])
```

---

## Troubleshooting

### Models Not Loading
```bash
# Check logs
docker-compose logs -f app

# Models download automatically on first run
# This takes 5-10 minutes the first time
# Subsequent starts are instant
```

### Connection Refused
```bash
# Check if services are running
docker-compose ps

# Restart if needed
docker-compose restart

# Check health
curl http://localhost:8006/health
```

### MongoDB Issues
```bash
# Check MongoDB status
docker-compose logs mongodb

# Restart MongoDB
docker-compose restart mongodb

# Test connection
docker exec -it yoga-mongodb mongosh
```

### Out of Memory
```bash
# Check GPU memory
nvidia-smi

# Reduce batch size in rag_engine.py:
MAX_RETRIEVAL_RESULTS = 1  # Instead of 3

# Or use CPU for embeddings
# In rag_engine.py, change:
embedder = SentenceTransformer(EMBED_MODEL, device='cpu')
```

---

## Important Commands

### Docker Commands
```bash
# Start services
docker-compose up -d

# Stop services
docker-compose down

# View logs
docker-compose logs -f app

# Restart services
docker-compose restart

# Remove everything (including data!)
docker-compose down -v
```

### API Commands
```bash
# Health check
curl http://localhost:8006/health

# Chat
curl -X POST http://localhost:8006/chat/ \
  -F "input=YOUR_QUESTION" \
  -F "session_id=SESSION_ID"

# Reset session
curl -X POST http://localhost:8006/reset-session/ \
  -F "session_id=SESSION_ID"

# API documentation
open http://localhost:8006/docs
```

### MongoDB Commands
```bash
# Connect to MongoDB
docker exec -it yoga-mongodb mongosh

# In mongosh:
use yoga_rag_db
show collections
db.checkpoints.count()
db.checkpoints.find().pretty().limit(1)
```

---

## Configuration

### Change Similarity Threshold

Edit `.env`:
```bash
SIMILARITY_THRESHOLD=0.55  # Lower = more RAG, higher = more Web
```

Or edit `rag_engine.py`:
```python
class RAGEngine:
    SIM_THRESHOLD = 0.55  # Adjust here
```

### Change Language

```bash
# In client.py or curl
lang="Hindi"  # or "Tamil", "Bengali", etc.
```

### Change Port

Edit `.env`:
```bash
API_PORT=8080  # Change from 8006
```

And `docker-compose.yml`:
```yaml
ports:
  - "8080:8080"  # Change both sides
```

---

## Data Files

Place these in `data/` directory:
- `General_Yoga_Questions_fixed.jsonl`
- `Mann-ki-Baat.jsonl`
- `Which-asanas-build-strength-and-flexibility.jsonl`
- `Which-texts-are-the-foundational-work-on-yoga-philosophy.jsonl`
- `Yoga_Sutas_of_Patanjali.jsonl`

Format: One JSON object per line
```json
{"id": "1", "question": "What is yoga?", "answer": "...", "reference": "..."}
```

See `data/README.md` for detailed format specs.

---

## Next Steps

1. **Explore the API**
   - Visit http://localhost:8006/docs
   - Try different questions
   - Test multi-turn conversations

2. **Customize Prompts**
   - Edit `prompt.py`
   - Restart: `docker-compose restart app`

3. **Add More Data**
   - Create new JSONL files
   - Edit `rag_engine.py` DATA_FILES
   - Rebuild: `docker-compose up -d --build`

4. **Monitor Performance**
   - Check logs: `docker-compose logs -f`
   - MongoDB stats: see above commands
   - GPU usage: `watch -n 1 nvidia-smi`

---

## Resources

- **Full Documentation**: See `README.md`
- **Architecture Details**: See `CHANGES.md`
- **API Docs**: http://localhost:8006/docs
- **Data Format**: See `data/README.md`

---

## Support

If you encounter issues:

1. Check logs: `docker-compose logs -f app`
2. Verify data files are present: `ls data/`
3. Test MongoDB: `docker-compose logs mongodb`
4. Check GPU: `nvidia-smi`
5. Review README.md troubleshooting section

---

**🙏 Namaste! You're all set to start chatting with your Yoga RAG bot!**
