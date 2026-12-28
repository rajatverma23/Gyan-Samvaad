from langchain.messages import AnyMessage, SystemMessage, HumanMessage, AIMessage
from typing_extensions import TypedDict, Annotated
import operator
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver  # In-memory checkpointing!
from rag_engine import RAGEngine
from prompt import system_prompt
import time

# Initialize RAG Engine (this loads all models and vector stores)
print("Initializing RAG Engine...")
rag_engine = RAGEngine()
print("RAG Engine ready!")


class MessagesState(TypedDict):
    """
    State schema for the conversation workflow
    
    UPDATED: Added 'docs' field to track retrieved documents
    """
    input_msg: str
    messages: Annotated[list[AnyMessage], operator.add]
    llm_calls: int
    lang: str
    store_used: str
    similarity_score: float
    retrieval_method: str
    context: str
    docs: list  # ADDED: Store retrieved documents for reference extraction


def preprocess_message(state: dict) -> dict:
    """Node 1: Preprocess user input"""
    print("\n[NODE 1: Preprocess]")
    return {"messages": [HumanMessage(content=state["input_msg"])]}


def route_and_retrieve(state: dict) -> dict:
    """
    Node 2: Route query and retrieve relevant context
    
    UPDATED: Now stores retrieved documents in state
    """
    print("\n[NODE 2: Route & Retrieve]")
    
    query = state["input_msg"]
    
    # Route to appropriate knowledge base
    store_name = rag_engine.route_query(query)
    print(f"  → Routed to: {store_name}")
    
    # Retrieve documents with similarity score
    docs, similarity_score = rag_engine.retrieve(query, store_name, k=3)
    print(f"  → Similarity score: {similarity_score:.3f}")
    
    # Decide between RAG and Web based on threshold
    if similarity_score >= rag_engine.SIM_THRESHOLD:
        print(f"  ✅ Using RAG (score >= {rag_engine.SIM_THRESHOLD})")
        context = rag_engine.build_context(docs, store_name)
        retrieval_method = "rag"
    else:
        print(f"  🌐 Using Web Search (score < {rag_engine.SIM_THRESHOLD})")
        docs = rag_engine.web_search(query, max_results=3)
        context = rag_engine.build_context(docs, "web")
        retrieval_method = "web"
    
    return {
        "store_used": store_name,
        "similarity_score": similarity_score,
        "retrieval_method": retrieval_method,
        "context": context,
        "docs": docs
    }


def generate_answer(state: dict) -> dict:
    """
    Node 3: Generate final answer using LLM
    """
    print("\n[NODE 3: Generate Answer]")
    
    query = state["input_msg"]
    context = state["context"]
    retrieval_method = state.get("retrieval_method", "unknown")
    docs = state.get("docs", [])
    
    # Build conversation-aware prompt
    conversation_context = ""
    if len(state.get("messages", [])) > 1:
        recent_messages = state["messages"][-6:-1]
        conv_parts = []
        for msg in recent_messages:
            if isinstance(msg, HumanMessage):
                conv_parts.append(f"User: {msg.content}")
            elif isinstance(msg, AIMessage):
                conv_parts.append(f"Assistant: {msg.content}")
        conversation_context = "\n".join(conv_parts)
    
    # Generate answer using RAG engine
    answer = rag_engine.generate_answer(
        query=query,
        context=context,
        conversation_history=conversation_context,
        lang=state.get("lang", "English"),
        docs=docs
    )
    
    print(f"  → Generated {len(answer)} characters")
    
    return {
        "messages": [AIMessage(content=answer)],
        "llm_calls": state.get("llm_calls", 0) + 1
    }

def make_workflow():
    """
    Build the LangGraph workflow with in-memory checkpointing
    
    No MongoDB required!
    """
    print("\n[Building Workflow - In-Memory Mode]")
    
    # Initialize state graph
    agent_builder = StateGraph(MessagesState)
    
    # Add nodes
    agent_builder.add_node("preprocess", preprocess_message)
    agent_builder.add_node("route_and_retrieve", route_and_retrieve)
    agent_builder.add_node("generate_answer", generate_answer)
    
    # Define edges (workflow path)
    agent_builder.add_edge(START, "preprocess")
    agent_builder.add_edge("preprocess", "route_and_retrieve")
    agent_builder.add_edge("route_and_retrieve", "generate_answer")
    agent_builder.add_edge("generate_answer", END)
    
    print("  ✓ Workflow built successfully (in-memory storage)")
    
    return agent_builder


# For standalone testing
if __name__ == "__main__":
    import uuid
    
    print("\n" + "="*60)
    print("YOGA RAG CHATBOT - Standalone Test Mode (In-Memory)")
    print("="*60)
    
    # Build and compile workflow with in-memory storage
    wf = make_workflow()
    memory = MemorySaver()  # In-memory checkpointing
    agent = wf.compile(checkpointer=memory)
    
    # Generate session ID
    session_id = str(uuid.uuid4())
    print(f"\nSession ID: {session_id}")
    print("Type 'exit' or 'quit' to stop, 'reset' to start new conversation.")
    print("⚠️  Conversations stored in memory only (lost on restart)\n")
    
    while True:
        user_input = input("You: ").strip()
        
        if user_input.lower() in {"exit", "quit"}:
            print("Namaste! 🙏")
            break
        
        if user_input.lower() == "reset":
            session_id = str(uuid.uuid4())
            print(f"✓ New session started: {session_id}\n")
            continue
        
        if not user_input:
            continue
        
        # Configure with session
        config = {"configurable": {"thread_id": session_id}}
        
        # Run workflow
        state = agent.invoke({"input_msg": user_input, "lang": "English"}, config)
        
        # Display response
        assistant_message = state["messages"][-1].content
        print(f"\nAssistant:\n{assistant_message}")
        
        # Display metadata
        print(f"\n[Metadata: {state.get('retrieval_method')} | "
              f"{state.get('store_used')} | "
              f"score={state.get('similarity_score', 0):.2f}]\n")