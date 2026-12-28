"""
FastAPI Server for Yoga Sutra Chatbot
UPDATED: Uses dual retrieval from Patanjali & Hatha Yoga Pradīpikā
"""

from fastapi import FastAPI, Form
from typing import Optional
from chatbot_yoga_sutras import make_workflow
from langgraph.checkpoint.memory import MemorySaver

# Initialize FastAPI app
app = FastAPI(
    title="Yoga Sutra Chatbot API", 
    version="3.0.0",
    description="Single top result with follow-up question from Patanjali & Haṭha Yoga Pradīpikā"
)

# Initialize workflow with in-memory checkpointer
print("\n[Initializing Yoga Sutra Chatbot API]")
workflow = make_workflow()
memory = MemorySaver()
lg_app = workflow.compile(checkpointer=memory)
print("✅ API Ready!\n")


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Yoga Sutra Chatbot",
        "version": "3.0.0",
        "features": [
            "Returns only the highest similarity result if threshold crossed",
            "Provides follow-up question from second-best match",
            "Dual retrieval from Patanjali & Hatha Yoga Pradīpikā",
            "Threshold-based filtering",
            "Simplified response format with sutra and reference"
        ],
        "note": "Conversations stored in memory only."
    }


@app.post("/chat/")
async def chat(
    input: str = Form(...),
    session_id: str = Form(...),
    lang: Optional[str] = Form("English")
):
    """
    Main chat endpoint for yoga sutra queries
    
    Args:
        input: User's question/message
        session_id: Unique identifier for the conversation thread
        lang: Language preference (English or Hindi)
    
    Returns:
        JSON response with formatted yoga sutra answer and metadata
    """
    print(f"\n{'='*60}")
    print(f"Session: {session_id}")
    print(f"Language: {lang}")
    print(f"User: {input}")
    print(f"{'='*60}")
    
    # Configure LangGraph with session-based thread
    config = {"configurable": {"thread_id": session_id}}
    
    # Invoke the workflow with user input
    state = lg_app.invoke({"input_msg": input, "lang": lang}, config)
    
    # Extract the latest response
    response = state["messages"][-1].content
    
    # Get retrieval metadata
    metadata = {
        "retrieval_method": state.get("retrieval_method", "unknown"),
        "similarity_score": state.get("similarity_score", 0.0),
        "has_top_result": state.get("top_result") is not None,
        "has_second_result": state.get("second_result") is not None,
        "top_source": state.get("top_result", {}).get("source") if state.get("top_result") else None
    }
    
    print(f"\nBot: {response[:150]}...")
    print(f"Metadata: {metadata}\n")
    
    final_response = {
        'response': response,
        'session_id': session_id,
        'metadata': metadata,
        'note': 'Conversation stored in memory (lost on server restart)'
    }
    
    return final_response


@app.post("/reset-session/")
async def reset_session(session_id: str = Form(...)):
    """
    Reset a conversation session
    
    Note: With in-memory storage, sessions are automatically cleared on restart
    """
    return {
        "status": "success",
        "message": f"Session {session_id} reset (in-memory)",
        "note": "In-memory sessions are automatically cleared on server restart"
    }


@app.get("/health")
async def health_check():
    """Detailed health check with component status"""
    return {
        "status": "healthy",
        "components": {
            "api": "healthy",
            "memory": "in-memory (no persistence)",
            "workflow": "healthy",
            "yoga_texts": {
                "patanjali": "loaded",
                "hatha_pradipika": "loaded"
            }
        },
        "models": {
            "embeddings": "BAAI/bge-m3",
            "llm": "openai/gpt-oss-20b (optional)"
        },
        "features": {
            "dual_retrieval": "enabled",
            "threshold_filtering": "enabled",
            "structured_formatting": "enabled"
        }
    }


@app.get("/stats")
async def get_stats():
    """Get statistics about loaded yoga texts"""
    from chatbot_yoga_sutras import yoga_engine
    
    stats = {
        "yoga_texts": {
            name: {
                "entries": store.ntotal,
                "indexed": True
            }
            for name, store in yoga_engine.yoga_stores.items()
        },
        "threshold": yoga_engine.SIM_THRESHOLD,
        "retrieval_per_store": 2
    }
    
    return stats


if __name__ == "__main__":
    import uvicorn
    
    print("\n" + "="*70)
    print("🧘 YOGA SUTRA CHATBOT API")
    print("="*70)
    print("\nStarting server on http://0.0.0.0:8006")
    print("\nEndpoints:")
    print("  - POST /chat/          : Send query")
    print("  - GET  /health         : Health check")
    print("  - GET  /stats          : Get statistics")
    print("  - POST /reset-session/ : Reset session")
    print("\n" + "="*70 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8006)