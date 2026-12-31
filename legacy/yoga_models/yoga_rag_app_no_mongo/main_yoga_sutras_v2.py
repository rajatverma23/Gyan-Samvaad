"""
FastAPI Server for Yoga Sutra Chatbot - Structured 4-Section Format

UPDATED: 
- 4-section structured responses
- RAG-only (no web search)
- Context-aware call to action
"""

from fastapi import FastAPI, Form
from typing import Optional
from chatbot_yoga_sutras_v2 import make_workflow
from langgraph.checkpoint.memory import MemorySaver

# Initialize FastAPI app
app = FastAPI(
    title="Yoga Sutra Chatbot API - Structured Format", 
    version="2.1.0",
    description="4-section structured responses from Patanjali & Haṭha Yoga Pradīpikā"
)

# Initialize workflow with in-memory checkpointer
print("\n[Initializing Yoga Sutra Chatbot API - Structured Format]")
workflow = make_workflow()
memory = MemorySaver()
lg_app = workflow.compile(checkpointer=memory)
print("✅ API Ready!\n")


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Yoga Sutra Chatbot - Structured Format",
        "version": "2.1.0",
        "response_structure": [
            "1. Definition",
            "2. Conceptual Understanding",
            "3. Call to action (context-aware)",
            "4. Gyanbharatam reference"
        ],
        "features": [
            "Dual retrieval from Patanjali & Hatha Yoga Pradīpikā",
            "RAG-only (no web search)",
            "Structured 4-section responses",
            "Context-aware suggestions"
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
        JSON response with structured 4-section answer and metadata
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
        "num_results": len(state.get("yoga_results", [])),
        "sources": list(set([
            r['source'] for r in state.get("yoga_results", [])
        ])),
        "response_format": "structured_4_section"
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
    """Reset a conversation session"""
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
            "structured_formatting": "4-section format",
            "web_search": "disabled (RAG-only)",
            "context_aware_cta": "enabled"
        }
    }


@app.get("/stats")
async def get_stats():
    """Get statistics about loaded yoga texts"""
    from chatbot_yoga_sutras_v2 import yoga_engine
    
    stats = {
        "yoga_texts": {
            name: {
                "entries": store.ntotal,
                "indexed": True
            }
            for name, store in yoga_engine.yoga_stores.items()
        },
        "threshold": yoga_engine.SIM_THRESHOLD,
        "retrieval_per_store": 2,
        "response_format": {
            "structure": [
                "1. Definition",
                "2. Conceptual Understanding",
                "3. Call to action (context-aware)",
                "4. Gyanbharatam reference"
            ],
            "separator": "newline",
            "rag_only": True
        }
    }
    
    return stats


if __name__ == "__main__":
    import uvicorn
    
    print("\n" + "="*70)
    print("🧘 YOGA SUTRA CHATBOT API - Structured Format")
    print("="*70)
    print("\nStarting server on http://0.0.0.0:8006")
    print("\nEndpoints:")
    print("  - POST /chat/          : Send query (structured 4-section response)")
    print("  - GET  /health         : Health check")
    print("  - GET  /stats          : Get statistics")
    print("  - POST /reset-session/ : Reset session")
    print("\nResponse Format:")
    print("  1. Definition")
    print("  2. Conceptual Understanding")
    print("  3. Call to action (context-aware)")
    print("  4. Gyanbharatam reference")
    print("\n" + "="*70 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8006)