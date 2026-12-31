from fastapi import FastAPI, Form
from typing import Optional
from pymongo import MongoClient
from chatbot import make_workflow
from mongo_db import MongoDBSaver
import os

# MongoDB Configuration
os.environ['MONGO_DB_HOST'] = os.getenv('MONGO_DB_HOST', '10.67.19.154')
os.environ['MONGO_DB_PORT'] = os.getenv('MONGO_DB_PORT', '27017')
os.environ['MONGO_DB_COLLECTION_NAME'] = os.getenv('MONGO_DB_COLLECTION_NAME', 'yoga_rag_db')

app = FastAPI(title="Yoga RAG Chatbot API", version="1.0.0")

# Initialize MongoDB and workflow
client = MongoClient(
    host=os.environ['MONGO_DB_HOST'], 
    port=int(os.environ['MONGO_DB_PORT'])
)
memory = MongoDBSaver(client=client, db_name=os.environ['MONGO_DB_COLLECTION_NAME'])
workflow = make_workflow()
lg_app = workflow.compile(checkpointer=memory)


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Yoga RAG Chatbot",
        "version": "1.0.0"
    }


@app.post("/chat/")
async def chat(
    input: str = Form(...),
    session_id: str = Form(...),
    lang: Optional[str] = Form("English")
):
    """
    Main chat endpoint for multi-turn conversations
    
    Args:
        input: User's question/message
        session_id: Unique identifier for the conversation thread
        lang: Language preference (default: English)
    
    Returns:
        JSON response with bot's answer and session info
    """
    print(f"\n{'='*60}")
    print(f"Session: {session_id}")
    print(f"User: {input}")
    print(f"{'='*60}")
    
    # Configure LangGraph with session-based thread
    config = {"configurable": {"thread_id": session_id}}
    
    # Invoke the workflow with user input
    event = lg_app.invoke({"input_msg": input, "lang": lang}, config)
    
    # Extract the latest response
    response = event["messages"][-1].content
    
    # Get retrieval metadata if available
    metadata = {
        "store_used": event.get("store_used", "unknown"),
        "similarity_score": event.get("similarity_score", 0.0),
        "retrieval_method": event.get("retrieval_method", "unknown")
    }
    
    print(f"Bot: {response[:100]}...")
    print(f"Metadata: {metadata}")
    
    final_response = {
        'response': response,
        'session_id': session_id,
        'metadata': metadata
    }
    
    return final_response


@app.post("/reset-session/")
async def reset_session(session_id: str = Form(...)):
    """
    Reset/clear a conversation session
    
    Args:
        session_id: The session to reset
    
    Returns:
        Confirmation message
    """
    config = {"configurable": {"thread_id": session_id}}
    memory.delete(config)
    
    return {
        "status": "success",
        "message": f"Session {session_id} has been reset",
        "session_id": session_id
    }


@app.get("/health")
async def health_check():
    """Detailed health check with component status"""
    try:
        # Check MongoDB connection
        client.admin.command('ping')
        mongo_status = "healthy"
    except Exception as e:
        mongo_status = f"unhealthy: {str(e)}"
    
    return {
        "status": "healthy",
        "components": {
            "api": "healthy",
            "mongodb": mongo_status,
            "workflow": "healthy"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)
