from fastapi import FastAPI, Form
from typing import Optional
from chatbot import make_workflow
from langgraph.checkpoint.memory import MemorySaver
import os

# Session tracking for first interactions
session_history = {}  # {session_id: is_first}

app = FastAPI(title="Yoga RAG Chatbot API (Menu + RAG)", version="2.0.0")

# Initialize workflow with in-memory checkpointer
workflow = make_workflow()
memory = MemorySaver()
lg_app = workflow.compile(checkpointer=memory)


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
    Main chat endpoint with menu navigation support
    
    Args:
        input: User's message/command
        session_id: Unique identifier for the conversation thread
        lang: Language preference (default: English)
    
    Returns:
        JSON response with bot's answer, mode, and session info
    """
    print(f"\n{'='*60}")
    print(f"Session: {session_id}")
    print(f"User: {input}")
    print(f"{'='*60}")
    
    # Check if this is first interaction for this session
    is_first = session_history.get(session_id, True)
    
    # Configure LangGraph with session-based thread
    config = {"configurable": {"thread_id": session_id}}
    
    # Invoke the workflow with user input
    event = lg_app.invoke({
        "input_msg": input, 
        "lang": lang,
        "is_first_interaction": is_first
    }, config)
    
    # Mark session as seen
    session_history[session_id] = False
    
    # Extract the latest response
    response = event["messages"][-1].content
    
    # Get current mode
    current_mode = event.get("mode", "main_menu")
    
    # Get retrieval metadata if available
    metadata = {
        "mode": current_mode,
        "store_used": event.get("store_used", "N/A"),
        "similarity_score": event.get("similarity_score", 0.0),
        "retrieval_method": event.get("retrieval_method", "menu")
    }
    
    print(f"Bot: {response[:100]}...")
    print(f"Mode: {current_mode}")
    print(f"Metadata: {metadata}")
    
    final_response = {
        'response': response,
        'session_id': session_id,
        'mode': current_mode,
        'metadata': metadata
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
            "workflow": "healthy",
            "menu_system": "active"
        },
        "features": {
            "predefined_questions": "8 questions available",
            "custom_questions": "RAG + Web search enabled"
        }
    }


@app.post("/reset-session/")
async def reset_session(session_id: str = Form(...)):
    """
    Reset a session to show main menu again
    
    Useful for starting fresh or debugging
    """
    if session_id in session_history:
        session_history[session_id] = True
    
    return {
        "status": "success",
        "message": f"Session {session_id} reset - will show main menu on next message"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)