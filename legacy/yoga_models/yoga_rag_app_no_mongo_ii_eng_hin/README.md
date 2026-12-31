# 🧘 Yoga RAG Chatbot - Simplified Version (No MongoDB)

A **simplified** production-ready conversational AI chatbot that combines RAG with web search fallback. This version uses **in-memory storage** instead of MongoDB for easier setup.

---

## 🌟 Key Difference: In-Memory vs MongoDB

### This Version (In-Memory)
✅ **No MongoDB needed** - Simpler setup  
✅ **Faster startup** - No database connection  
✅ **Same functionality** - Multi-turn conversations work  
✅ **Easier deployment** - Fewer dependencies  
❌ **Conversations lost on restart** - Not persistent  
❌ **Single instance only** - Can't scale horizontally  

### MongoDB Version (Full Persistence)
✅ Conversations survive server restarts  
✅ Multi-instance deployment  
✅ Resume conversations days/weeks later  
❌ Requires MongoDB setup  
❌ More complex deployment  

---

## 🚀 Quick Start (Even Simpler!)

### Option 1: Docker (2 Commands!)
```bash
# Start the app (no MongoDB!)
docker-compose up -d

# Test
python client.py
```

### Option 2: Local Python (3 Commands!)
```bash
# Install dependencies
pip install -r requirements.txt

# Start app (no database needed!)
uvicorn main:app --host 0.0.0.0 --port 8006

# Test
python client.py
```

**That's it! No MongoDB setup required!**

---

## ⚡ What You Get

### ✅ Everything Works
- Multi-turn conversations ✅
- RAG + Web search ✅
- Intelligent routing ✅
- Session management ✅
- REST API ✅
- Conversation history ✅*

*Within current session only

### ⚠️ Limitations
- Conversations cleared on server restart
- Can't run multiple app instances
- History limited to current session

---

## 📊 When to Use This Version

### ✅ Use In-Memory (This Version) When:
- **Quick testing** - Just want to try it out
- **Development** - Building and testing locally
- **Demo purposes** - Showing the system to others
- **Short sessions** - Users don't need long-term history
- **Simplicity** - Want minimal setup complexity
- **Learning** - Understanding how the system works

### ❌ Use MongoDB Version When:
- **Production deployment** - Real users in production
- **Long conversations** - Need to resume days later
- **Multiple instances** - Load balancing required
- **Audit trail** - Need conversation history logging
- **Enterprise** - Serious production environment

---

## 🎯 Example Usage

### Interactive Testing
```bash
$ python client.py

🧘 YOGA RAG CHATBOT - Interactive Client

🙋 You: What is pranayama?
🧘 Assistant: Pranayama is breath control...

🙋 You: How do I practice it?  # Remembers context!
🧘 Assistant: To practice pranayama...

# This works within the session!
# But lost if you restart the server
```

### REST API
```bash
# Multi-turn conversation works!
curl -X POST http://localhost:8006/chat/ \
  -F "input=What is yoga?" \
  -F "session_id=test-123"

curl -X POST http://localhost:8006/chat/ \
  -F "input=What are its benefits?" \
  -F "session_id=test-123"  # Same session = remembers context
```

---

## 🔄 How Memory Works

### During Server Running
```
Session A: "What is yoga?" → Bot remembers → "What are types?"
           ✅ Context maintained within session

Session B: "What is pranayama?" → Different session, no interference
           ✅ Sessions isolated from each other
```

### After Server Restart
```
[Restart server]

Session A: "Continue our conversation"
           ❌ Previous history lost
           
Solution: Just start a new conversation!
```

---

## 📁 Project Structure

```
yoga_rag_app_no_mongo/
├── main.py              # FastAPI (no MongoDB code!)
├── chatbot.py           # LangGraph (uses MemorySaver)
├── rag_engine.py        # Your RAG logic (unchanged)
├── prompt.py            # System prompts (unchanged)
├── client.py            # Test client (unchanged)
├── requirements.txt     # No pymongo/motor!
├── docker-compose.yml   # No MongoDB service!
├── Dockerfile           # Same as before
├── .env                 # Simplified config
└── data/               # Your JSONL files
```

**Notice**: No `mongo_db.py` file!

---

## 🔧 Configuration

### Adjust RAG Threshold
```bash
# In .env
SIMILARITY_THRESHOLD=0.55
```

### Change Port
```bash
# In .env
API_PORT=8080

# In docker-compose.yml
ports:
  - "8080:8080"
```

---

## 🧪 Testing

### Test the API
```bash
# Health check
curl http://localhost:8006/health

# Simple chat
curl -X POST http://localhost:8006/chat/ \
  -F "input=What is yoga?" \
  -F "session_id=test-123"

# Multi-turn (same session!)
curl -X POST http://localhost:8006/chat/ \
  -F "input=What are its benefits?" \
  -F "session_id=test-123"
```

### Interactive Client
```bash
python client.py
```

---

## 💾 Migration Path

### Start Simple → Scale Later

**Phase 1: Development (Use This Version)**
```bash
# Quick setup, test your RAG logic
docker-compose up -d
# Develop and test
```

**Phase 2: Production (Switch to MongoDB)**
```bash
# When ready for production, switch to full version
# Just swap the files:
# - main.py → main_with_mongo.py
# - chatbot.py → chatbot_with_mongo.py
# - docker-compose.yml → docker-compose_with_mongo.yml
```

---

## 🆚 Version Comparison

| Feature | In-Memory (This) | MongoDB (Full) |
|---------|------------------|----------------|
| Setup Complexity | ⭐⭐ Easy | ⭐⭐⭐⭐ Complex |
| Startup Time | ⚡ Instant | 🐢 Slower |
| Multi-turn Chat | ✅ Yes | ✅ Yes |
| Survive Restart | ❌ No | ✅ Yes |
| Scale Horizontal | ❌ No | ✅ Yes |
| Production Ready | ⚠️ Limited | ✅ Full |
| Dependencies | Fewer | More |
| Best For | Dev/Test | Production |

---

## 🎓 Technical Details

### How In-Memory Storage Works

```python
from langgraph.checkpoint.memory import MemorySaver

# Instead of MongoDB:
memory = MemorySaver()  # Stores in RAM

# Build workflow
agent = workflow.compile(checkpointer=memory)

# Sessions stored in Python dictionary
# Lost when process ends
```

### What Happens on Restart

**Before Restart:**
```python
# User has 3-turn conversation
Session "abc": [Turn1, Turn2, Turn3] ← stored in RAM
```

**After Restart:**
```python
# Memory cleared
Session "abc": [] ← empty, history lost
```

**Solution:** Just start fresh conversations!

---

## 🚨 Important Notes

### ⚠️ Things to Know

1. **Conversations NOT saved between restarts**
   - This is expected behavior
   - Not a bug, it's by design
   - Use MongoDB version for persistence

2. **Multiple server instances won't share state**
   - Each instance has its own memory
   - Don't use load balancer with this version
   - Use MongoDB version for multi-instance

3. **Memory grows during runtime**
   - Long-running servers accumulate history
   - Restart periodically to clear
   - Or use MongoDB version for better management

### ✅ When It's Perfect

This version is **perfect** for:
- Development and testing
- Demos and presentations
- Learning the system
- Quick prototypes
- Local experimentation

---

## 📚 Documentation

### For This Version
- This README - How to use in-memory version
- `QUICKSTART.md` - 5-minute setup guide

### For MongoDB Version
- See `yoga_rag_chatbot_complete.zip`
- Full README with MongoDB setup
- Production deployment guide

---

## 🔄 Switching to MongoDB Version

When you're ready for production:

### Step 1: Get MongoDB Version
```bash
# Extract the full version
unzip yoga_rag_chatbot_complete.zip
```

### Step 2: Compare Files
```bash
# Key differences:
# - main.py: Adds MongoDB client
# - chatbot.py: Uses MongoDBSaver instead of MemorySaver
# - docker-compose.yml: Adds MongoDB service
# - requirements.txt: Adds pymongo, motor
```

### Step 3: Migrate
```bash
# Copy your data files
cp -r yoga_rag_app_no_mongo/data/* yoga_rag_app/data/

# Start MongoDB version
cd yoga_rag_app
docker-compose up -d
```

---

## 🎉 Summary

This simplified version gives you:

✅ **All the functionality** of the full version  
✅ **Much simpler setup** - No MongoDB!  
✅ **Same RAG + Web search** logic  
✅ **Multi-turn conversations** within sessions  
✅ **Perfect for development** and testing  
✅ **Easy to deploy** with Docker  

Just remember:
⚠️ Conversations lost on restart  
⚠️ Not for production with long-term users  
⚠️ Single instance only  

**Perfect for getting started quickly! 🚀**

---

## 📞 Getting Help

### Quick Commands
```bash
# Start app
docker-compose up -d

# View logs
docker-compose logs -f app

# Stop app
docker-compose down

# Test
python client.py
```

### Common Issues

**"Conversations not saved"**
- This is expected! Use MongoDB version for persistence

**"Can't resume old conversation"**
- Conversations are session-only in this version

**"Need production deployment"**
- Switch to MongoDB version for production

---

## 🙏 Namaste!

You now have a **simplified Yoga RAG Chatbot** that:
- Works immediately (no MongoDB setup!)
- Supports multi-turn conversations
- Perfect for development and testing
- Easy to upgrade to MongoDB version later

**Start chatting right away!** 🧘‍♂️
