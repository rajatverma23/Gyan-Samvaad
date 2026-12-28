from fastapi import FastAPI, Form
from typing import Optional
from chatbot import make_workflow
import os

# No MongoDB needed!
app = FastAPI(title="Yoga RAG Chatbot API (In-Memory)", version="1.0.0")

# Initialize workflow with in-memory checkpointer
workflow = make_workflow()
lg_app = workflow.compile()


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Yoga RAG Chatbot",
        "version": "1.0.0",
        "note": "Conversations stored in memory only."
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
        'metadata': metadata,
        'note': 'Conversation stored in memory (lost on server restart)'
    }
    
    return final_response


@app.get("/health")
async def health_check():
    """Detailed health check with component status"""
    return {
        "status": "healthy",
        "components": {
            "api": "healthy",
            "memory": "in-memory (no persistence)",
            "workflow": "healthy"
        },
        "note": "MongoDB not required for this version"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)
