# 🧘 Yoga RAG Chatbot - Multi-turn Conversational AI

A production-ready conversational AI chatbot that intelligently combines **Retrieval-Augmented Generation (RAG)** with **web search fallback** for answering yoga-related questions. Built with **LangChain**, **LangGraph**, and **FastAPI**.

---

## 🌟 Features

### Core Capabilities
- ✅ **Multi-turn Conversations**: Stateful conversations with memory across sessions
- 🎯 **Intelligent Routing**: LLM-based routing to 5 specialized knowledge bases
- 📚 **RAG System**: FAISS vector search with semantic similarity matching
- 🌐 **Web Search Fallback**: Automatic web search when RAG confidence is low
- 💾 **Persistent Memory**: MongoDB-based conversation checkpointing
- 🌍 **Multi-language Support**: Respond in user's preferred language
- 🚀 **Production Ready**: Dockerized deployment with GPU support

### Technical Stack
- **Framework**: FastAPI for REST API
- **Conversation Management**: LangChain + LangGraph state machines
- **LLM**: GPT-OSS-20B (20 billion parameters)
- **Embeddings**: BAAI/bge-base-en-v1.5
- **Router**: Qwen 2.5 1.5B Instruct
- **Vector Store**: FAISS
- **Database**: MongoDB for conversation persistence
- **Web Search**: DuckDuckGo

---

## 📁 Project Structure

```
yoga_rag_app/
├── main.py                 # FastAPI server & endpoints
├── chatbot.py             # LangGraph workflow & state management
├── rag_engine.py          # RAG logic: routing, retrieval, generation
├── mongo_db.py            # MongoDB checkpoint system
├── prompt.py              # System prompts & templates
├── client.py              # Test client for API
├── requirements.txt       # Python dependencies
├── Dockerfile            # Container definition
├── docker-compose.yml    # Multi-service orchestration
├── .env                  # Environment variables
├── .env.example          # Template for environment config
├── .gitignore           # Git ignore rules
├── data/                # Knowledge base (JSONL files)
│   ├── General_Yoga_Questions_fixed.jsonl
│   ├── Mann-ki-Baat.jsonl
│   ├── Which-asanas-build-strength-and-flexibility.jsonl
│   ├── Which-texts-are-the-foundational-work-on-yoga-philosophy.jsonl
│   └── Yoga_Sutas_of_Patanjali.jsonl
└── logs/                # Application logs
```

---

## 🏗️ Architecture Overview

### Conversation Flow

```
User Query
    ↓
FastAPI Endpoint (/chat/)
    ↓
LangGraph Workflow
    ↓
    ┌──────────────────────┐
    │  1. Preprocess       │  Convert to HumanMessage
    └──────────┬───────────┘
               ↓
    ┌──────────────────────┐
    │  2. Route & Retrieve │  
    │  - Route to KB       │  (Qwen 1.5B Router)
    │  - Search vectors    │  (FAISS + BGE embeddings)
    │  - Check threshold   │  (Similarity score)
    │  - RAG or Web?       │  (Decision point)
    └──────────┬───────────┘
               ↓
    ┌──────────────────────┐
    │  3. Generate Answer  │
    │  - Load context      │
    │  - Include history   │
    │  - Generate response │  (GPT-OSS-20B)
    └──────────┬───────────┘
               ↓
    ┌──────────────────────┐
    │  4. Save Checkpoint  │  (MongoDB)
    └──────────┬───────────┘
               ↓
Return Response + Metadata
```

### Key Components

#### 1. **main.py** - API Server
- FastAPI application with RESTful endpoints
- Session-based conversation management
- Health checks and monitoring
- **Endpoints**:
  - `POST /chat/`: Main chat endpoint
  - `POST /reset-session/`: Reset conversation
  - `GET /health`: Health check

#### 2. **chatbot.py** - Workflow Manager
- LangGraph state machine with 3 nodes:
  1. **preprocess**: Message preparation
  2. **route_and_retrieve**: RAG/Web decision
  3. **generate_answer**: LLM response generation
- Maintains conversation state across turns
- Tracks metadata (routing, scores, methods)

#### 3. **rag_engine.py** - RAG Intelligence
- **Model Loading**: GPT-OSS-20B, BGE embeddings, Qwen router
- **Vector Stores**: 5 FAISS indices for specialized domains
- **Routing**: LLM-based query classification
- **Retrieval**: Top-k semantic search
- **Web Fallback**: DuckDuckGo search when RAG fails
- **Answer Generation**: Context-aware LLM prompting

#### 4. **mongo_db.py** - Persistence Layer
- Custom MongoDB checkpoint saver for LangGraph
- Stores conversation state and history
- Enables session resumption across restarts
- Thread-based isolation (one checkpoint per session)

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.10+**
- **NVIDIA GPU** (recommended for models)
- **Docker & Docker Compose** (for containerized deployment)
- **MongoDB** (or use Docker Compose)

### Option 1: Local Development (Without Docker)

#### 1. Clone and Setup
```bash
# Create project directory
mkdir yoga_rag_app && cd yoga_rag_app

# (Copy all files from the provided code)

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

#### 2. Prepare Data
```bash
# Create data directory
mkdir -p data

# Place your JSONL files in the data/ directory:
# - General_Yoga_Questions_fixed.jsonl
# - Mann-ki-Baat.jsonl
# - Which-asanas-build-strength-and-flexibility.jsonl
# - Which-texts-are-the-foundational-work-on-yoga-philosophy.jsonl
# - Yoga_Sutas_of_Patanjali.jsonl
```

#### 3. Start MongoDB
```bash
# Option A: Use Docker
docker run -d -p 27017:27017 --name yoga-mongodb \
  mongodb/mongodb-community-server:7.0

# Option B: Use local MongoDB installation
# (Make sure MongoDB is running on localhost:27017)
```

#### 4. Configure Environment
```bash
# Copy and edit .env file
cp .env.example .env

# Edit .env with your settings
nano .env
```

#### 5. Run the Application
```bash
# Start the API server
uvicorn main:app --host 0.0.0.0 --port 8006 --reload

# In another terminal, test with the client
python client.py
```

---

### Option 2: Docker Deployment (Recommended)

#### 1. Setup
```bash
# Place your data files in the data/ directory
mkdir -p data logs huggingface_cache

# Configure environment
cp .env.example .env
```

#### 2. Build and Run
```bash
# Build and start all services
docker-compose up -d

# Check logs
docker-compose logs -f app

# Check health
curl http://localhost:8006/health
```

#### 3. Test
```bash
# Use the client
python client.py

# Or test with curl
curl -X POST http://localhost:8006/chat/ \
  -F "input=What is yoga?" \
  -F "session_id=test-123" \
  -F "lang=English"
```

#### 4. Stop Services
```bash
docker-compose down

# To also remove volumes (MongoDB data)
docker-compose down -v
```

---

## 📖 Usage Examples

### Python Client (Interactive)

```bash
python client.py
```

**Example Session:**
```
🧘 YOGA RAG CHATBOT - Interactive Client
======================================================================

✓ Connected to API (Status: healthy)
✓ Session ID: 550e8400-e29b-41d4-a716-446655440000

Commands:
  - Type your question to chat
  - 'reset' to start a new conversation
  - 'history' to view conversation history
  - 'exit' or 'quit' to leave

----------------------------------------------------------------------

🙋 You: What are the benefits of yoga?

⏳ Thinking...

🧘 Assistant: Yoga offers numerous benefits for physical, mental, and 
spiritual well-being. Physically, it improves flexibility, strength, 
balance, and posture. Mentally, it reduces stress and anxiety, enhances 
focus and clarity, and promotes better sleep. Spiritually, yoga helps 
connect mind, body, and consciousness, leading to inner peace...

✅ [RAG] general_yoga | Similarity: 0.782

🙋 You: Can you elaborate on the mental benefits?

⏳ Thinking...

🧘 Assistant: Certainly! Building on what we discussed, the mental 
benefits of yoga are profound. Regular practice activates the 
parasympathetic nervous system, reducing cortisol levels and promoting 
relaxation...

✅ [RAG] general_yoga | Similarity: 0.756
```

### REST API (curl)

```bash
# Single query
curl -X POST http://localhost:8006/chat/ \
  -F "input=What are the 8 limbs of yoga?" \
  -F "session_id=session-123" \
  -F "lang=English"

# Response
{
  "response": "The 8 limbs of yoga, or Ashtanga Yoga as described in Patanjali's Yoga Sutras...",
  "session_id": "session-123",
  "metadata": {
    "store_used": "patanjali_sutras",
    "similarity_score": 0.89,
    "retrieval_method": "rag"
  }
}

# Reset conversation
curl -X POST http://localhost:8006/reset-session/ \
  -F "session_id=session-123"
```

### Python API

```python
import requests

# Initialize session
session_id = "my-unique-session"
api_url = "http://localhost:8006/chat/"

def ask_question(question):
    response = requests.post(api_url, data={
        "input": question,
        "session_id": session_id,
        "lang": "English"
    })
    return response.json()

# Multi-turn conversation
response1 = ask_question("What is pranayama?")
print(response1["response"])

response2 = ask_question("How do I practice it?")
print(response2["response"])  # Context-aware!
```

---

## 🎯 Key Differences from Your Original Code

### What's New?

#### 1. **Multi-turn Conversation Support**
**Original:** Stateless, each query independent
```python
# Original
answer = answer_query(query)  # No memory
```

**New:** Stateful with conversation history
```python
# New
state = agent.invoke({"input_msg": query}, config)
# Automatically remembers previous exchanges
```

#### 2. **LangGraph State Machine**
**Original:** Sequential function calls
```python
# Original
store = route_query(query)
docs, score = retrieve(query, store)
answer = generate_answer(query, context)
```

**New:** Graph-based workflow with state persistence
```python
# New
workflow: preprocess → route_and_retrieve → generate_answer
# State flows through nodes, saved to MongoDB
```

#### 3. **MongoDB Checkpointing**
**Original:** No persistence
**New:** Every conversation step saved to MongoDB
- Resume conversations after restart
- Access conversation history
- Session-based isolation

#### 4. **FastAPI REST API**
**Original:** CLI-only interface
**New:** Production REST API
- HTTP endpoints
- Session management
- Health checks
- Multi-client support

#### 5. **Enhanced Context Awareness**
**Original:** Only current query used
```python
prompt = ANSWER_PROMPT.format(context=context, question=query)
```

**New:** Includes conversation history
```python
# Automatically includes last 6 messages (3 exchanges)
prompt = build_prompt(query, context, conversation_history)
```

#### 6. **Improved Error Handling**
- Connection retries
- Graceful fallbacks
- Detailed error messages
- Health monitoring

#### 7. **Docker Deployment**
**Original:** Manual setup required
**New:** One-command deployment
```bash
docker-compose up -d
```

---

## ⚙️ Configuration

### Environment Variables (.env)

```bash
# MongoDB
MONGO_DB_HOST=localhost          # MongoDB host
MONGO_DB_PORT=27017             # MongoDB port
MONGO_DB_COLLECTION_NAME=yoga_rag_db  # Database name

# RAG Settings
SIMILARITY_THRESHOLD=0.55       # RAG vs Web threshold (0.0-1.0)
MAX_RETRIEVAL_RESULTS=3         # Number of RAG documents
MAX_WEB_RESULTS=3              # Number of web results

# LLM Settings
MAX_NEW_TOKENS=512             # Max response length
TEMPERATURE=0.7                # Creativity (0.0-1.0)
```

### Knowledge Base Routing

The system routes queries to 5 specialized knowledge bases:

| Route | Description | Example Queries |
|-------|-------------|-----------------|
| `general_yoga` | General yoga questions | "What is yoga?", "Benefits of yoga" |
| `mann_ki_baat` | PM Modi's speeches on yoga | "Mann ki Baat yoga", "Government yoga initiatives" |
| `asanas` | Yoga poses and techniques | "How to do headstand?", "Warrior pose benefits" |
| `yoga_texts` | Classical texts and philosophy | "Bhagavad Gita", "Vedas", "Upanishads" |
| `patanjali_sutras` | Yoga Sutras of Patanjali | "8 limbs of yoga", "Yamas and Niyamas" |

---

## 🔧 Advanced Configuration

### Adjusting RAG Threshold

The `SIMILARITY_THRESHOLD` determines when to use RAG vs. web search:

- **Higher (0.7-0.9)**: More conservative, uses web search more often
- **Medium (0.5-0.7)**: Balanced approach (recommended)
- **Lower (0.3-0.5)**: More aggressive RAG usage

Edit in `rag_engine.py`:
```python
class RAGEngine:
    SIM_THRESHOLD = 0.55  # Adjust this value
```

### Using Different Models

Edit `rag_engine.py`:
```python
class RAGEngine:
    EMBED_MODEL = "BAAI/bge-base-en-v1.5"  # Change embedding model
    LLM_MODEL = "openai/gpt-oss-20b"       # Change main LLM
    ROUTER_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"  # Change router
```

### GPU Memory Optimization

If running on limited GPU memory:

1. **Use quantization**:
```python
llm = AutoModelForCausalLM.from_pretrained(
    LLM_MODEL,
    device_map="auto",
    load_in_8bit=True  # Add this
)
```

2. **Reduce batch size**:
```python
MAX_RETRIEVAL_RESULTS = 1  # Instead of 3
```

3. **Use CPU for embeddings**:
```python
embedder = SentenceTransformer(EMBED_MODEL, device='cpu')
```

---

## 🧪 Testing

### Unit Tests
```bash
# Run chatbot standalone
python chatbot.py

# Test RAG engine
python -c "from rag_engine import RAGEngine; engine = RAGEngine()"
```

### Integration Tests
```bash
# Test API endpoints
curl http://localhost:8006/health

# Test chat
python client.py "What is yoga?"

# Test session management
python -c "
import requests
session = 'test-123'
requests.post('http://localhost:8006/chat/', 
    data={'input': 'Hello', 'session_id': session})
requests.post('http://localhost:8006/reset-session/', 
    data={'session_id': session})
"
```

---

## 📊 Monitoring & Debugging

### View Logs
```bash
# Docker logs
docker-compose logs -f app

# Local logs (if configured)
tail -f logs/app.log
```

### MongoDB Inspection
```bash
# Connect to MongoDB
mongosh localhost:27017

# View databases
show dbs

# Use yoga database
use yoga_rag_db

# View collections
show collections

# Query checkpoints
db.checkpoints.find().pretty()

# Count conversations
db.checkpoints.distinct("thread_id").length
```

### Debug Mode

Edit `main.py`:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

---

## 🚨 Troubleshooting

### Common Issues

#### 1. **Models Not Loading**
```
Error: Could not find model...
```
**Solution**: Models will download on first run. Ensure:
- Stable internet connection
- ~50GB free disk space
- HuggingFace cache directory writable

#### 2. **MongoDB Connection Failed**
```
Error: Could not connect to MongoDB...
```
**Solution**:
- Check MongoDB is running: `docker ps | grep mongodb`
- Verify port: `netstat -an | grep 27017`
- Check firewall rules

#### 3. **CUDA Out of Memory**
```
RuntimeError: CUDA out of memory
```
**Solution**:
- Reduce `MAX_RETRIEVAL_RESULTS`
- Use 8-bit quantization
- Close other GPU processes

#### 4. **Data Files Not Found**
```
FileNotFoundError: data/...jsonl
```
**Solution**:
- Ensure data files are in `data/` directory
- Check file names match exactly
- Verify file permissions

#### 5. **Web Search Fails**
```
Error: DDGS search failed
```
**Solution**:
- Web search is a fallback, not critical
- Check internet connectivity
- May be temporary API rate limiting

---

## 📚 API Documentation

Once running, visit:
- **Swagger UI**: http://localhost:8006/docs
- **ReDoc**: http://localhost:8006/redoc

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

---

## 📄 License

This project is licensed under the MIT License.

---

## 🙏 Acknowledgments

- **YogaBot** for architecture inspiration
- **LangChain** and **LangGraph** for conversation framework
- **HuggingFace** for model hosting
- **OpenAI** for GPT-OSS model
- **BAAI** for BGE embeddings
- **Qwen** team for the router model

---

## 📞 Support

For issues, questions, or contributions:
- Open an issue on GitHub
- Check documentation at `/docs` endpoint
- Review logs for debugging

---

## 🎉 You're Ready!

Your Yoga RAG Chatbot is now running with:
- ✅ Multi-turn conversations
- ✅ Intelligent RAG + Web search
- ✅ Session persistence
- ✅ Production-ready API
- ✅ GPU acceleration
- ✅ Docker deployment

**Namaste! 🙏**
