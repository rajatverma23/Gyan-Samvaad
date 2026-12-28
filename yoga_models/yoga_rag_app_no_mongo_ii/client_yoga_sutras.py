"""
Test client for Yoga Sutra Chatbot API

Usage:
    python client_yoga_sutras.py
    
Features:
    - Interactive CLI chat
    - Session management
    - Detailed metadata display
"""

import requests
import uuid
import json
from typing import Optional

API_URL = "http://localhost:8006"


class YogaSutraChatClient:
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
    
    def get_stats(self) -> dict:
        """Get yoga text statistics"""
        response = requests.get(f"{self.base_url}/stats")
        response.raise_for_status()
        return response.json()
    
    def print_metadata(self, metadata: dict):
        """Pretty print metadata"""
        method = metadata.get("retrieval_method", "unknown")
        score = metadata.get("similarity_score", 0.0)
        has_top = metadata.get("has_top_result", False)
        has_second = metadata.get("has_second_result", False)
        top_source = metadata.get("top_source", "N/A")
        
        icon = "✅" if method == "yoga_sutras" else "⚠️"
        print(f"\n{icon} [{method.upper()}] | Score: {score:.3f}")
        print(f"   Top Result: {'Yes' if has_top else 'No'} | Follow-up: {'Yes' if has_second else 'No'}")
        
        if top_source:
            source_names = {
                "patanjali": "Patanjali Yoga Sutra",
                "hatha_pradipika": "Haṭha Yoga Pradīpikā"
            }
            print(f"   Source: {source_names.get(top_source, top_source)}")


def interactive_chat():
    """Interactive chat session"""
    print("\n" + "="*70)
    print("🧘 YOGA SUTRA CHATBOT - Interactive Client")
    print("="*70)
    
    client = YogaSutraChatClient()
    
    # Health check
    try:
        health = client.health_check()
        print(f"\n✅ Connected to API (Status: {health['status']})")
        
        # Show loaded texts
        stats = client.get_stats()
        print(f"\n📚 Loaded Yoga Texts:")
        for name, info in stats['yoga_texts'].items():
            display_name = {
                "patanjali": "Patanjali Yoga Sutra",
                "hatha_pradipika": "Haṭha Yoga Pradīpikā"
            }.get(name, name)
            print(f"   • {display_name}: {info['entries']} entries")
        print(f"   • Similarity Threshold: {stats['threshold']}")
        
    except Exception as e:
        print(f"\n❌ Failed to connect to API: {e}")
        print("Make sure the server is running: python main_yoga_sutras.py")
        return
    
    print(f"\n✅ Session ID: {client.session_id}")
    print("\nCommands:")
    print("  - Type your yoga question to chat")
    print("  - 'reset' to start a new conversation")
    print("  - 'history' to view conversation history")
    print("  - 'lang' to change language (eng/hin)")
    print("  - 'exit' or 'quit' to leave")
    print("\n" + "-"*70)
    
    current_lang = "English"
    
    while True:
        try:
            user_input = input("\n🙋 You: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() in {"exit", "quit"}:
                print("\n🙏 Namaste! Thank you for exploring yoga wisdom.")
                break
            
            if user_input.lower() == "reset":
                result = client.reset_session()
                print(f"\n✅ {result['message']}")
                print(f"✅ New Session ID: {client.session_id}")
                continue
            
            if user_input.lower() == "lang":
                print("\nSelect language:")
                print("  1. English")
                print("  2. Hindi")
                choice = input("Enter 1 or 2: ").strip()
                if choice == "1":
                    current_lang = "English"
                    print("✅ Language set to English")
                elif choice == "2":
                    current_lang = "Hindi"
                    print("✅ Language set to Hindi")
                else:
                    print("❌ Invalid choice")
                continue
            
            if user_input.lower() == "history":
                print(f"\n📜 Conversation History ({len(client.conversation_history)} exchanges):")
                print("-"*70)
                for i, exchange in enumerate(client.conversation_history, 1):
                    print(f"\n[{i}] You: {exchange['user']}")
                    print(f"    Bot: {exchange['assistant'][:200]}...")
                    meta = exchange['metadata']
                    print(f"    ({meta.get('retrieval_method')} | "
                          f"score={meta.get('similarity_score', 0):.2f} | "
                          f"top={'Yes' if meta.get('has_top_result') else 'No'})")
                print("-"*70)
                continue
            
            # Send message
            print("\n⏳ Searching yoga texts...")
            result = client.chat(user_input, lang=current_lang)
            
            # Display response
            print(f"\n🧘 Yoga Wisdom:\n{'-'*70}")
            print(result['response'])
            print('-'*70)
            
            # Display metadata
            client.print_metadata(result.get('metadata', {}))
        
        except requests.exceptions.RequestException as e:
            print(f"\n❌ API Error: {e}")
        except KeyboardInterrupt:
            print("\n\n🙏 Namaste! Interrupted by user.")
            break
        except Exception as e:
            print(f"\n❌ Unexpected error: {e}")


def test_predefined_queries():
    """Test with predefined queries"""
    client = YogaSutraChatClient()
    
    test_queries = [
        ("What is yoga?", "English"),
        ("What should be done to attain Raja Yoga?", "English"),
        ("What are the benefits of pranayama?", "English"),
        ("योग क्या है?", "Hindi")
    ]
    
    print("\n" + "="*70)
    print("🧘 YOGA SUTRA CHATBOT - Automated Tests")
    print("="*70)
    
    for i, (query, lang) in enumerate(test_queries, 1):
        print(f"\n[Test {i}/{len(test_queries)}]")
        print(f"Query: {query}")
        print(f"Language: {lang}")
        print("-"*70)
        
        try:
            result = client.chat(query, lang)
            print(f"\nResponse:\n{result['response']}")
            client.print_metadata(result.get('metadata', {}))
        except Exception as e:
            print(f"Error: {e}")
        
        print("\n" + "="*70)


if __name__ == "__main__":
    import sys
    
    # Check for command line arguments
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        # Automated test mode
        test_predefined_queries()
    elif len(sys.argv) > 1:
        # Single query mode
        query = " ".join(sys.argv[1:])
        client = YogaSutraChatClient()
        try:
            result = client.chat(query)
            print(f"\nQuery: {query}")
            print("-"*70)
            print(f"\nResponse:\n{result['response']}")
            client.print_metadata(result.get('metadata', {}))
        except Exception as e:
            print(f"Error: {e}")
    else:
        # Interactive mode
        interactive_chat()