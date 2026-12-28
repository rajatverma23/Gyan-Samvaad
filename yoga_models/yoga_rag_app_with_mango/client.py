"""
Test client for Yoga RAG Chatbot API

Usage:
    python client.py
    
Features:
    - Interactive CLI chat
    - Session management
    - Conversation history
    - Session reset
"""

import requests
import uuid
import json
from typing import Optional

API_URL = "http://localhost:8006"  # Change if deployed elsewhere


class YogaChatClient:
    def __init__(self, base_url: str = API_URL):
        self.base_url = base_url
        self.session_id = str(uuid.uuid4())
        self.conversation_history = []
    
    def chat(self, message: str, lang: str = "English") -> dict:
        """Send a message and get response"""
        payload = {
            "input": message,
            "session_id": self.session_id,
            "lang": lang
        }
        
        response = requests.post(f"{self.base_url}/chat/", data=payload)
        response.raise_for_status()
        
        result = response.json()
        
        # Store in history
        self.conversation_history.append({
            "user": message,
            "assistant": result["response"],
            "metadata": result.get("metadata", {})
        })
        
        return result
    
    def reset_session(self):
        """Reset the current session"""
        payload = {"session_id": self.session_id}
        response = requests.post(f"{self.base_url}/reset-session/", data=payload)
        response.raise_for_status()
        
        # Generate new session ID
        self.session_id = str(uuid.uuid4())
        self.conversation_history = []
        
        return response.json()
    
    def health_check(self) -> dict:
        """Check API health"""
        response = requests.get(f"{self.base_url}/health")
        response.raise_for_status()
        return response.json()
    
    def print_metadata(self, metadata: dict):
        """Pretty print metadata"""
        method = metadata.get("retrieval_method", "unknown")
        store = metadata.get("store_used", "unknown")
        score = metadata.get("similarity_score", 0.0)
        
        icon = "✅" if method == "rag" else "🌐"
        print(f"\n{icon} [{method.upper()}] {store} | Similarity: {score:.3f}")


def interactive_chat():
    """Interactive chat session"""
    print("\n" + "="*70)
    print("🧘 YOGA RAG CHATBOT - Interactive Client")
    print("="*70)
    
    client = YogaChatClient()
    
    # Health check
    try:
        health = client.health_check()
        print(f"\n✓ Connected to API (Status: {health['status']})")
    except Exception as e:
        print(f"\n✗ Failed to connect to API: {e}")
        print("Make sure the server is running: uvicorn main:app --reload")
        return
    
    print(f"✓ Session ID: {client.session_id}")
    print("\nCommands:")
    print("  - Type your question to chat")
    print("  - 'reset' to start a new conversation")
    print("  - 'history' to view conversation history")
    print("  - 'exit' or 'quit' to leave")
    print("\n" + "-"*70)
    
    while True:
        try:
            user_input = input("\n🙋 You: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() in {"exit", "quit"}:
                print("\n🙏 Namaste! Thank you for using Yoga RAG Chatbot.")
                break
            
            if user_input.lower() == "reset":
                result = client.reset_session()
                print(f"\n✓ {result['message']}")
                print(f"✓ New Session ID: {client.session_id}")
                continue
            
            if user_input.lower() == "history":
                print(f"\n📜 Conversation History ({len(client.conversation_history)} exchanges):")
                print("-"*70)
                for i, exchange in enumerate(client.conversation_history, 1):
                    print(f"\n[{i}] You: {exchange['user']}")
                    print(f"    Bot: {exchange['assistant'][:100]}...")
                    meta = exchange['metadata']
                    print(f"    ({meta.get('retrieval_method')} | {meta.get('store_used')})")
                print("-"*70)
                continue
            
            # Send message
            print("\n⏳ Thinking...")
            result = client.chat(user_input)
            
            # Display response
            print(f"\n🧘 Assistant: {result['response']}")
            
            # Display metadata
            client.print_metadata(result.get('metadata', {}))
        
        except requests.exceptions.RequestException as e:
            print(f"\n✗ API Error: {e}")
        except KeyboardInterrupt:
            print("\n\n🙏 Namaste! Interrupted by user.")
            break
        except Exception as e:
            print(f"\n✗ Unexpected error: {e}")


def test_single_query(query: str, lang: str = "English"):
    """Test a single query (for debugging)"""
    client = YogaChatClient()
    
    print(f"\nQuery: {query}")
    print(f"Language: {lang}")
    print(f"Session: {client.session_id}")
    print("-"*70)
    
    try:
        result = client.chat(query, lang)
        print(f"\nResponse:\n{result['response']}")
        client.print_metadata(result.get('metadata', {}))
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    import sys
    
    # Check for command line arguments
    if len(sys.argv) > 1:
        # Single query mode
        query = " ".join(sys.argv[1:])
        test_single_query(query)
    else:
        # Interactive mode
        interactive_chat()
