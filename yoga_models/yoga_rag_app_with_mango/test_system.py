#!/usr/bin/env python3
"""
Quick System Test Script

Tests all components of the Yoga RAG Chatbot system.
Run this after setup to verify everything works.
"""

import sys
import time
import requests
from typing import Dict, List, Tuple

API_URL = "http://localhost:8006"
TESTS_PASSED = 0
TESTS_FAILED = 0


def print_header(text: str):
    """Print a formatted header"""
    print(f"\n{'='*70}")
    print(f"  {text}")
    print(f"{'='*70}\n")


def print_result(test_name: str, passed: bool, message: str = ""):
    """Print test result"""
    global TESTS_PASSED, TESTS_FAILED
    
    if passed:
        TESTS_PASSED += 1
        status = "✅ PASS"
    else:
        TESTS_FAILED += 1
        status = "❌ FAIL"
    
    print(f"{status} | {test_name}")
    if message:
        print(f"        {message}")


def test_api_connection() -> bool:
    """Test 1: API Server Connection"""
    try:
        response = requests.get(f"{API_URL}/", timeout=5)
        if response.status_code == 200:
            print_result("API Server Connection", True, "Server is responding")
            return True
        else:
            print_result("API Server Connection", False, 
                        f"Unexpected status code: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print_result("API Server Connection", False, 
                    "Cannot connect. Is the server running?")
        return False
    except Exception as e:
        print_result("API Server Connection", False, str(e))
        return False


def test_health_check() -> Tuple[bool, Dict]:
    """Test 2: Health Check Endpoint"""
    try:
        response = requests.get(f"{API_URL}/health", timeout=5)
        data = response.json()
        
        if data.get("status") == "healthy":
            mongo_status = data.get("components", {}).get("mongodb", "unknown")
            if mongo_status == "healthy":
                print_result("Health Check", True, 
                           f"All components healthy")
                return True, data
            else:
                print_result("Health Check", False, 
                           f"MongoDB unhealthy: {mongo_status}")
                return False, data
        else:
            print_result("Health Check", False, 
                        f"System unhealthy: {data}")
            return False, data
    except Exception as e:
        print_result("Health Check", False, str(e))
        return False, {}


def test_simple_chat() -> bool:
    """Test 3: Simple Chat Request"""
    try:
        response = requests.post(
            f"{API_URL}/chat/",
            data={
                "input": "What is yoga?",
                "session_id": "test-simple",
                "lang": "English"
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            if "response" in data and len(data["response"]) > 0:
                preview = data["response"][:50]
                print_result("Simple Chat", True, 
                           f"Response: {preview}...")
                return True
            else:
                print_result("Simple Chat", False, "Empty response")
                return False
        else:
            print_result("Simple Chat", False, 
                        f"Status code: {response.status_code}")
            return False
    except requests.exceptions.Timeout:
        print_result("Simple Chat", False, 
                    "Request timed out (models may be loading)")
        return False
    except Exception as e:
        print_result("Simple Chat", False, str(e))
        return False


def test_multi_turn_conversation() -> bool:
    """Test 4: Multi-turn Conversation"""
    session_id = "test-multi-turn"
    
    try:
        # First question
        response1 = requests.post(
            f"{API_URL}/chat/",
            data={
                "input": "What is pranayama?",
                "session_id": session_id,
                "lang": "English"
            },
            timeout=30
        )
        
        if response1.status_code != 200:
            print_result("Multi-turn Conversation", False, 
                        "First request failed")
            return False
        
        time.sleep(1)  # Brief pause
        
        # Follow-up question (tests conversation memory)
        response2 = requests.post(
            f"{API_URL}/chat/",
            data={
                "input": "How do I practice it?",
                "session_id": session_id,
                "lang": "English"
            },
            timeout=30
        )
        
        if response2.status_code == 200:
            data2 = response2.json()
            # Check if response references the previous context
            response_text = data2["response"].lower()
            context_indicators = ["pranayama", "breath", "practice"]
            
            if any(indicator in response_text for indicator in context_indicators):
                print_result("Multi-turn Conversation", True, 
                           "Context maintained across turns")
                return True
            else:
                print_result("Multi-turn Conversation", False, 
                           "Context not maintained")
                return False
        else:
            print_result("Multi-turn Conversation", False, 
                        "Follow-up request failed")
            return False
            
    except Exception as e:
        print_result("Multi-turn Conversation", False, str(e))
        return False


def test_session_reset() -> bool:
    """Test 5: Session Reset"""
    session_id = "test-reset"
    
    try:
        # First, create a conversation
        requests.post(
            f"{API_URL}/chat/",
            data={
                "input": "Remember this number: 42",
                "session_id": session_id,
                "lang": "English"
            },
            timeout=30
        )
        
        time.sleep(1)
        
        # Reset the session
        reset_response = requests.post(
            f"{API_URL}/reset-session/",
            data={"session_id": session_id},
            timeout=5
        )
        
        if reset_response.status_code == 200:
            data = reset_response.json()
            if data.get("status") == "success":
                print_result("Session Reset", True, 
                           "Session cleared successfully")
                return True
            else:
                print_result("Session Reset", False, 
                           f"Unexpected response: {data}")
                return False
        else:
            print_result("Session Reset", False, 
                        f"Status code: {reset_response.status_code}")
            return False
            
    except Exception as e:
        print_result("Session Reset", False, str(e))
        return False


def test_metadata() -> bool:
    """Test 6: Metadata in Response"""
    try:
        response = requests.post(
            f"{API_URL}/chat/",
            data={
                "input": "What are asanas?",
                "session_id": "test-metadata",
                "lang": "English"
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            metadata = data.get("metadata", {})
            
            required_keys = ["store_used", "similarity_score", "retrieval_method"]
            has_all_keys = all(key in metadata for key in required_keys)
            
            if has_all_keys:
                method = metadata.get("retrieval_method")
                store = metadata.get("store_used")
                score = metadata.get("similarity_score")
                print_result("Metadata", True, 
                           f"Method: {method}, Store: {store}, Score: {score:.2f}")
                return True
            else:
                print_result("Metadata", False, 
                           "Missing metadata keys")
                return False
        else:
            print_result("Metadata", False, 
                        f"Status code: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Metadata", False, str(e))
        return False


def test_language_support() -> bool:
    """Test 7: Multi-language Support"""
    try:
        response = requests.post(
            f"{API_URL}/chat/",
            data={
                "input": "What is yoga?",
                "session_id": "test-lang",
                "lang": "Hindi"
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            if "response" in data and len(data["response"]) > 0:
                print_result("Language Support", True, 
                           "Hindi language parameter accepted")
                return True
            else:
                print_result("Language Support", False, "Empty response")
                return False
        else:
            print_result("Language Support", False, 
                        f"Status code: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Language Support", False, str(e))
        return False


def run_all_tests():
    """Run all system tests"""
    print_header("🧘 YOGA RAG CHATBOT - SYSTEM TEST")
    
    print("Starting system tests...\n")
    print("Note: First-time model loading may take 5-10 minutes.")
    print("      Chat tests may timeout initially - this is normal.\n")
    
    # Run tests in sequence
    tests = [
        ("API Connection", test_api_connection),
        ("Health Check", test_health_check),
        ("Simple Chat", test_simple_chat),
        ("Multi-turn Conversation", test_multi_turn_conversation),
        ("Session Reset", test_session_reset),
        ("Metadata", test_metadata),
        ("Language Support", test_language_support),
    ]
    
    for i, (name, test_func) in enumerate(tests, 1):
        print(f"\nTest {i}/{len(tests)}: {name}")
        print("-" * 70)
        test_func()
        time.sleep(0.5)  # Brief pause between tests
    
    # Print summary
    print_header("TEST SUMMARY")
    total_tests = TESTS_PASSED + TESTS_FAILED
    pass_rate = (TESTS_PASSED / total_tests * 100) if total_tests > 0 else 0
    
    print(f"Total Tests:  {total_tests}")
    print(f"Passed:       {TESTS_PASSED} ✅")
    print(f"Failed:       {TESTS_FAILED} ❌")
    print(f"Pass Rate:    {pass_rate:.1f}%")
    
    if TESTS_FAILED == 0:
        print("\n🎉 ALL TESTS PASSED! Your system is working correctly.")
        return 0
    elif TESTS_PASSED == 0:
        print("\n⚠️  ALL TESTS FAILED! Check if the server is running.")
        print("    Run: docker-compose up -d")
        print("    Or:  uvicorn main:app --reload")
        return 1
    else:
        print(f"\n⚠️  {TESTS_FAILED} test(s) failed. Check logs for details.")
        print("    Logs: docker-compose logs -f app")
        return 1


if __name__ == "__main__":
    exit_code = run_all_tests()
    sys.exit(exit_code)
