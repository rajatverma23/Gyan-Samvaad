"""
Chatbot with Dual Yoga Text Retrieval
UPDATED: Integrated Patanjali & Hatha Yoga Pradīpikā dual querying
"""

from langchain.messages import AnyMessage, SystemMessage, HumanMessage, AIMessage
from typing_extensions import TypedDict, Annotated
import operator
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from rag_engine_yoga_sutras import YogaSutraRAGEngine
from prompt_yoga_sutras import system_prompt, yoga_sutra_system_prompt
import time

# Initialize Yoga Sutra RAG Engine
print("Initializing Yoga Sutra RAG Engine...")
yoga_engine = YogaSutraRAGEngine()
print("Yoga Sutra RAG Engine ready!")


class MessagesState(TypedDict):
    """
    State schema for the conversation workflow
    """
    input_msg: str
    messages: Annotated[list[AnyMessage], operator.add]
    llm_calls: int
    lang: str
    retrieval_method: str
    similarity_score: float
    top_result: dict  # Single highest scoring entry (crossed threshold)
    second_result: dict  # Second-best entry for follow-up (may be below threshold)


def preprocess_message(state: dict) -> dict:
    """Node 1: Preprocess user input"""
    print("\n[NODE 1: Preprocess]")
    return {"messages": [HumanMessage(content=state["input_msg"])]}


def retrieve_yoga_texts(state: dict) -> dict:
    """
    Node 2: Retrieve from both Patanjali and Hatha Yoga Pradīpikā
    
    Returns only the TOP result if it crosses threshold.
    Always retrieves second-best for follow-up question (regardless of threshold).
    
    Returns:
        - top_result: Single best entry if it crosses threshold, else None
        - second_result: Second-best entry for follow-up (can be below threshold)
        - similarity_score: Highest similarity score
        - retrieval_method: "yoga_sutras" or "no_results"
    """
    print("\n[NODE 2: Dual Yoga Text Retrieval - Top Result Only]")
    
    query = state["input_msg"]
    
    # Retrieve from both yoga texts (increase k to ensure we get enough results)
    all_results = yoga_engine.retrieve_from_yoga_texts(query, k_per_store=3)
    
    # Sort by similarity score (highest first)
    all_results.sort(key=lambda x: x['similarity_score'], reverse=True)
    
    # Extract top 2 results
    top_result = all_results[0] if all_results else None
    second_result = all_results[1] if len(all_results) > 1 else None
    
    # Check if top result crosses threshold
    if top_result and top_result['similarity_score'] >= yoga_engine.SIM_THRESHOLD:
        print(f"  ✅ Top result crosses threshold: {top_result['similarity_score']:.3f}")
        print(f"  → Top matched Q: {top_result['question'][:60]}...")
        
        if second_result:
            print(f"  → Second-best score: {second_result['similarity_score']:.3f}")
            print(f"  → Second matched Q: {second_result['question'][:60]}...")
        
        return {
            "top_result": top_result,
            "second_result": second_result,
            "similarity_score": top_result['similarity_score'],
            "retrieval_method": "yoga_sutras"
        }
    else:
        # Top result didn't cross threshold
        if top_result:
            print(f"  ⚠️  Top result below threshold: {top_result['similarity_score']:.3f} < {yoga_engine.SIM_THRESHOLD}")
        else:
            print(f"  ⚠️  No results found")
        
        # Still keep second result for follow-up
        if second_result:
            print(f"  → Will suggest follow-up from second-best: {second_result['question'][:60]}...")
        
        return {
            "top_result": None,
            "second_result": second_result,
            "similarity_score": top_result['similarity_score'] if top_result else 0.0,
            "retrieval_method": "no_results"
        }


def generate_answer(state: dict) -> dict:
    """
    Node 3: Generate formatted yoga response with follow-up question
    """
    print("\n[NODE 3: Format Response]")
    
    query = state["input_msg"]
    top_result = state.get("top_result")
    second_result = state.get("second_result")
    user_lang = state.get("lang", "English")
    retrieval_method = state.get("retrieval_method", "no_results")
    
    # Format response with top result and follow-up from second
    formatted_response = yoga_engine.format_yoga_response(top_result, second_result, user_lang)
    
    if top_result:
        print(f"  ✅ Formatted top result with follow-up question")
    else:
        print(f"  ℹ️  Returned apology with follow-up suggestion")
    
    return {
        "messages": [AIMessage(content=formatted_response)],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


def make_workflow():
    """
    Build the LangGraph workflow with in-memory checkpointing
    """
    print("\n[Building Yoga Sutra Workflow - In-Memory Mode]")
    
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
    print("YOGA SUTRA CHATBOT - Standalone Test Mode")
    print("="*60)
    
    # Build and compile workflow
    wf = make_workflow()
    memory = MemorySaver()
    agent = wf.compile(checkpointer=memory)
    
    # Generate session ID
    session_id = str(uuid.uuid4())
    print(f"\nSession ID: {session_id}")
    print("Type 'exit' or 'quit' to stop, 'reset' to start new conversation.")
    print("⚠️  Conversations stored in memory only (lost on restart)\n")
    
    # Test queries
    test_queries = [
        "What is yoga?",
        "What should be done to attain Raja Yoga?",
        "What are the benefits of pranayama?",
        "Tell me about meditation"
    ]
    
    print("\n[Running Test Queries]\n")
    
    for query in test_queries:
        print("="*80)
        print(f"YOU: {query}")
        print("="*80)
        
        # Configure with session
        config = {"configurable": {"thread_id": session_id}}
        
        # Run workflow
        state = agent.invoke({"input_msg": query, "lang": "English"}, config)
        
        # Display response
        assistant_message = state["messages"][-1].content
        print(f"\nASSISTANT:\n{assistant_message}\n")
        
        # Display metadata
        print(f"[Metadata: {state.get('retrieval_method')} | "
              f"top_score={state.get('similarity_score', 0):.3f} | "
              f"has_top={state.get('top_result') is not None} | "
              f"has_second={state.get('second_result') is not None}]\n")
        
        time.sleep(1)  # Brief pause between queries
    
    print("\n" + "="*60)
    print("Test Complete!")
    print("="*60)