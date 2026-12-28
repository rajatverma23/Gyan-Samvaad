"""
Chatbot with Dual Yoga Text Retrieval - Structured 4-Section Format

UPDATED: 
- Uses structured response format
- RAG-only (no web search)
- Passes query context for call-to-action generation
"""

from langchain.messages import AnyMessage, SystemMessage, HumanMessage, AIMessage
from typing_extensions import TypedDict, Annotated
import operator
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from rag_engine_yoga_sutras_v2 import YogaSutraRAGEngine
import time

# Initialize Yoga Sutra RAG Engine
print("Initializing Yoga Sutra RAG Engine (Structured Format)...")
yoga_engine = YogaSutraRAGEngine()
print("Yoga Sutra RAG Engine ready!")


class MessagesState(TypedDict):
    """State schema for the conversation workflow"""
    input_msg: str
    messages: Annotated[list[AnyMessage], operator.add]
    llm_calls: int
    lang: str
    retrieval_method: str
    similarity_score: float
    yoga_results: list  # Stores retrieved yoga text entries


def preprocess_message(state: dict) -> dict:
    """Node 1: Preprocess user input"""
    print("\n[NODE 1: Preprocess]")
    return {"messages": [HumanMessage(content=state["input_msg"])]}


def retrieve_yoga_texts(state: dict) -> dict:
    """
    Node 2: Retrieve from both Patanjali and Hatha Yoga Pradīpikā
    
    RAG-ONLY: No web search fallback
    """
    print("\n[NODE 2: Dual Yoga Text Retrieval - RAG Only]")
    
    query = state["input_msg"]
    
    # Retrieve from both yoga texts (top 2 from each)
    results = yoga_engine.retrieve_from_yoga_texts(query, k_per_store=2)
    
    if results:
        # Get highest similarity score
        top_score = max(r['similarity_score'] for r in results)
        
        print(f"  ✅ Found {len(results)} relevant entries")
        print(f"  → Top similarity: {top_score:.3f}")
        
        return {
            "yoga_results": results,
            "similarity_score": top_score,
            "retrieval_method": "yoga_sutras"
        }
    else:
        print(f"  ⚠️  No results above threshold ({yoga_engine.SIM_THRESHOLD})")
        
        return {
            "yoga_results": [],
            "similarity_score": 0.0,
            "retrieval_method": "no_results"
        }


def generate_answer(state: dict) -> dict:
    """
    Node 3: Generate structured 4-section response
    
    Format:
    1. Definition
    2. Conceptual Understanding
    3. Call to action
    4. Gyanbharatam reference
    """
    print("\n[NODE 3: Format Structured Response]")
    
    query = state["input_msg"]
    results = state.get("yoga_results", [])
    user_lang = state.get("lang", "English")
    retrieval_method = state.get("retrieval_method", "no_results")
    
    if retrieval_method == "yoga_sutras" and results:
        # Format in structured 4-section format
        formatted_response = yoga_engine.format_yoga_response(
            results, 
            user_lang,
            user_query=query  # Pass query for context-aware call to action
        )
        
        print(f"  ✅ Formatted {len(results)} entries in 4-section structure")
    else:
        # No relevant yoga texts found
        formatted_response = yoga_engine._no_yoga_knowledge_response(user_lang)
        
        print(f"  ℹ️  Returned motivational message")
    
    return {
        "messages": [AIMessage(content=formatted_response)],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


def make_workflow():
    """Build the LangGraph workflow with in-memory checkpointing"""
    print("\n[Building Yoga Sutra Workflow - Structured Format Mode]")
    
    # Initialize state graph
    agent_builder = StateGraph(MessagesState)
    
    # Add nodes
    agent_builder.add_node("preprocess", preprocess_message)
    agent_builder.add_node("retrieve_yoga_texts", retrieve_yoga_texts)
    agent_builder.add_node("generate_answer", generate_answer)
    
    # Define workflow path
    agent_builder.add_edge(START, "preprocess")
    agent_builder.add_edge("preprocess", "retrieve_yoga_texts")
    agent_builder.add_edge("retrieve_yoga_texts", "generate_answer")
    agent_builder.add_edge("generate_answer", END)
    
    print("  ✅ Yoga Sutra workflow built successfully")
    
    return agent_builder


# For standalone testing
if __name__ == "__main__":
    import uuid
    
    print("\n" + "="*60)
    print("YOGA SUTRA CHATBOT - Structured Format Test")
    print("="*60)
    
    # Build and compile workflow
    wf = make_workflow()
    memory = MemorySaver()
    agent = wf.compile(checkpointer=memory)
    
    # Generate session ID
    session_id = str(uuid.uuid4())
    print(f"\nSession ID: {session_id}")
    print("⚠️  Conversations stored in memory only (lost on restart)\n")
    
    # Test queries
    test_queries = [
        ("What is yoga?", "English"),
        ("What are the benefits of pranayama?", "English"),
        ("योग क्या है?", "Hindi")
    ]
    
    print("\n[Running Test Queries]\n")
    
    for query, lang in test_queries:
        print("="*80)
        print(f"YOU: {query} (Language: {lang})")
        print("="*80)
        
        # Configure with session
        config = {"configurable": {"thread_id": session_id}}
        
        # Run workflow
        state = agent.invoke({"input_msg": query, "lang": lang}, config)
        
        # Display response
        assistant_message = state["messages"][-1].content
        print(f"\nASSISTANT:\n{assistant_message}\n")
        
        # Display metadata
        print(f"[Metadata: {state.get('retrieval_method')} | "
              f"score={state.get('similarity_score', 0):.3f} | "
              f"results={len(state.get('yoga_results', []))}]\n")
        
        time.sleep(1)
    
    print("\n" + "="*60)
    print("Test Complete!")
    print("="*60)