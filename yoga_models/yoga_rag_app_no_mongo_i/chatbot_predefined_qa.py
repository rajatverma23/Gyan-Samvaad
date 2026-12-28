from langchain.messages import AnyMessage, SystemMessage, HumanMessage, AIMessage
from typing_extensions import TypedDict, Annotated
import operator
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver  # In-memory checkpointing!
from rag_engine import RAGEngine
from prompt import system_prompt
from predefined_qa import (
    MAIN_MENU, QUESTIONS_MENU, CUSTOM_QUESTION_PROMPT,
    get_predefined_answer, is_menu_command, get_menu_by_mode
)
import time

# Initialize RAG Engine (this loads all models and vector stores)
print("Initializing RAG Engine...")
rag_engine = RAGEngine()
print("RAG Engine ready!")


class MessagesState(TypedDict):
    """
    State schema for the conversation workflow
    
    UPDATED: Added menu navigation fields
    """
    input_msg: str
    messages: Annotated[list[AnyMessage], operator.add]
    llm_calls: int
    lang: str
    store_used: str
    similarity_score: float
    retrieval_method: str
    context: str
    docs: list  # Store retrieved documents for reference extraction
    
    # Menu navigation fields
    mode: str  # 'main_menu', 'questions_menu', 'custom_question', 'rag_active'
    is_first_interaction: bool  # Show main menu on first message


def handle_menu_navigation(state: dict) -> dict:
    """
    Node 1: Handle menu commands and navigation
    
    Returns updated state with mode and appropriate menu message
    """
    print("\n[NODE 1: Menu Navigation]")
    
    user_input = state["input_msg"].strip()
    current_mode = state.get("mode", "main_menu")
    is_first = state.get("is_first_interaction", True)
    
    # Check if this is a menu command (M, Q, C, or number)
    cmd_check = is_menu_command(user_input)
    
    # First interaction - show main menu
    if is_first:
        print("  → First interaction, showing main menu")
        return {
            "messages": [AIMessage(content=MAIN_MENU)],
            "mode": "main_menu",
            "is_first_interaction": False
        }
    
    # Handle menu commands
    if cmd_check["is_command"]:
        action = cmd_check["action"]
        print(f"  → Command detected: {action}")
        
        if action == "show_main_menu":
            return {
                "messages": [AIMessage(content=MAIN_MENU)],
                "mode": "main_menu"
            }
        
        elif action == "show_questions":
            return {
                "messages": [AIMessage(content=QUESTIONS_MENU)],
                "mode": "questions_menu"
            }
        
        elif action == "custom_question_mode":
            return {
                "messages": [AIMessage(content=CUSTOM_QUESTION_PROMPT)],
                "mode": "custom_question"
            }
        
        elif action == "get_predefined":
            # Get predefined answer
            number = cmd_check["number"]
            result = get_predefined_answer(number)
            
            if result["found"]:
                answer = f"*Q: {result['question']}*\n\n{result['answer']}\n\n_👉 Type *Q* to return to questions, *M* for Main Menu_"
                return {
                    "messages": [AIMessage(content=answer)],
                    "mode": "questions_menu",
                    "retrieval_method": "predefined"
                }
            else:
                return {
                    "messages": [AIMessage(content=f"❌ Invalid question number. Please choose 1-9.\n\n{QUESTIONS_MENU}")],
                    "mode": "questions_menu"
                }
    
    # Handle mode-specific input (not a command)
    if current_mode == "main_menu":
        # User should select 1 or 2
        if user_input == "1":
            return {
                "messages": [AIMessage(content=QUESTIONS_MENU)],
                "mode": "questions_menu"
            }
        elif user_input == "2":
            return {
                "messages": [AIMessage(content=CUSTOM_QUESTION_PROMPT)],
                "mode": "custom_question"
            }
        else:
            return {
                "messages": [AIMessage(content=f"❌ Invalid option. Please choose 1 or 2.\n\n{MAIN_MENU}")],
                "mode": "main_menu"
            }
    
    elif current_mode == "questions_menu":
        # If not a number/command, prompt again
        return {
            "messages": [AIMessage(content=f"Please select a question number (1-9).\n\n{QUESTIONS_MENU}")],
            "mode": "questions_menu"
        }
    
    elif current_mode == "custom_question":
        # User entered a custom question - proceed to RAG
        print("  → Custom question detected, proceeding to RAG")
        return {
            "messages": [HumanMessage(content=user_input)],
            "mode": "rag_active"
        }
    
    elif current_mode == "rag_active":
        # Already in RAG mode, continue
        print("  → Continuing in RAG mode")
        return {
            "messages": [HumanMessage(content=user_input)],
            "mode": "rag_active"
        }
    
    # Default fallback
    return {
        "messages": [AIMessage(content=MAIN_MENU)],
        "mode": "main_menu"
    }


def should_use_rag(state: dict) -> str:
    """
    Conditional edge: Decide if we need RAG or menu is sufficient
    
    Returns:
        "rag" if we need RAG processing
        "end" if menu handled everything
    """
    mode = state.get("mode", "main_menu")
    
    if mode == "rag_active":
        print("[ROUTING] → Proceeding to RAG pipeline")
        return "rag"
    else:
        print("[ROUTING] → Menu handled, ending workflow")
        return "end"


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
    
    # Append navigation hint
    answer += "\n\n_👉 Type *Q* to return to questions, *M* for Main Menu_"
    
    return {
        "messages": [AIMessage(content=answer)],
        "llm_calls": state.get("llm_calls", 0) + 1,
        "mode": "custom_question"  # Stay in custom question mode
    }

def make_workflow():
    """
    Build the LangGraph workflow with menu navigation and conditional routing
    
    Workflow:
    1. Handle menu navigation first
    2. If RAG needed → route_and_retrieve → generate_answer
    3. If menu handled → end directly
    """
    print("\n[Building Workflow - Menu + RAG Mode]")
    
    # Initialize state graph
    agent_builder = StateGraph(MessagesState)
    
    # Add nodes
    agent_builder.add_node("menu_navigation", handle_menu_navigation)
    agent_builder.add_node("route_and_retrieve", route_and_retrieve)
    agent_builder.add_node("generate_answer", generate_answer)
    
    # Define edges with conditional routing
    agent_builder.add_edge(START, "menu_navigation")
    
    # Conditional edge: menu → rag or end
    agent_builder.add_conditional_edges(
        "menu_navigation",
        should_use_rag,
        {
            "rag": "route_and_retrieve",
            "end": END
        }
    )
    
    # RAG pipeline
    agent_builder.add_edge("route_and_retrieve", "generate_answer")
    agent_builder.add_edge("generate_answer", END)
    
    print("  ✓ Workflow built with menu system and RAG pipeline")
    
    return agent_builder


# For standalone testing
if __name__ == "__main__":
    import uuid
    
    print("\n" + "="*60)
    print("YOGA RAG CHATBOT - Menu + RAG Mode (In-Memory)")
    print("="*60)
    
    # Build and compile workflow with in-memory storage
    wf = make_workflow()
    memory = MemorySaver()  # In-memory checkpointing
    agent = wf.compile(checkpointer=memory)
    
    # Generate session ID
    session_id = str(uuid.uuid4())
    print(f"\nSession ID: {session_id}")
    print("Type 'exit' or 'quit' to stop")
    print("⚠️  Conversations stored in memory only (lost on restart)\n")
    
    # Track if this is the first interaction
    is_first = True
    
    while True:
        user_input = input("You: ").strip()
        
        if user_input.lower() in {"exit", "quit"}:
            print("Namaste! 🙏")
            break
        
        if not user_input:
            continue
        
        # Configure with session
        config = {"configurable": {"thread_id": session_id}}
        
        # Run workflow
        state = agent.invoke({
            "input_msg": user_input, 
            "lang": "English",
            "is_first_interaction": is_first
        }, config)
        
        # Update first interaction flag
        is_first = False
        
        # Display response
        assistant_message = state["messages"][-1].content
        print(f"\nAssistant:\n{assistant_message}")
        
        # Display metadata if available
        if state.get("retrieval_method"):
            print(f"\n[Metadata: {state.get('retrieval_method')} | "
                  f"{state.get('store_used', 'N/A')} | "
                  f"score={state.get('similarity_score', 0):.2f}]")
        
        print()