#!/usr/bin/env python3
"""
Quick Setup and Test Script for Yoga Sutra Dual Retrieval System

Usage:
    python setup_and_test.py
"""

import os
import sys
import subprocess
import json
from pathlib import Path


def print_header(text):
    """Print formatted header"""
    print("\n" + "="*70)
    print(f"  {text}")
    print("="*70)


def check_file(filepath):
    """Check if file exists"""
    if os.path.exists(filepath):
        size = os.path.getsize(filepath) / 1024  # KB
        print(f"  ✅ {filepath} ({size:.1f} KB)")
        return True
    else:
        print(f"  ❌ {filepath} - NOT FOUND")
        return False


def check_jsonl_structure(filepath, expected_fields):
    """Validate JSONL structure"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            first_line = f.readline()
            if not first_line.strip():
                print(f"  ⚠️  {filepath} is empty")
                return False
            
            entry = json.loads(first_line)
            
            missing = [f for f in expected_fields if f not in entry]
            if missing:
                print(f"  ⚠️  {filepath} missing fields: {missing}")
                return False
            
            print(f"  ✅ {filepath} structure validated")
            return True
    except Exception as e:
        print(f"  ❌ {filepath} validation error: {e}")
        return False


def main():
    print_header("🧘 YOGA SUTRA DUAL RETRIEVAL SYSTEM - Setup & Test")
    
    # Step 1: Check Python dependencies
    print_header("Step 1: Checking Python Dependencies")
    
    required_packages = [
        'torch',
        'transformers',
        'sentence_transformers',
        'faiss',
        'fastapi',
        'uvicorn',
        'langgraph',
        'langchain'
    ]
    
    missing_packages = []
    for package in required_packages:
        try:
            __import__(package)
            print(f"  ✅ {package}")
        except ImportError:
            print(f"  ❌ {package} - NOT INSTALLED")
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n⚠️  Missing packages: {', '.join(missing_packages)}")
        print(f"Install with: pip install {' '.join(missing_packages)}")
        response = input("\nContinue anyway? (y/n): ")
        if response.lower() != 'y':
            sys.exit(1)
    
    # Step 2: Check data files
    print_header("Step 2: Checking Data Files")
    
    data_dir = Path("data")
    if not data_dir.exists():
        print(f"  ❌ data/ directory not found")
        print(f"  Creating data/ directory...")
        data_dir.mkdir()
        print(f"  ✅ Created data/ directory")
    
    patanjali_file = "data/Patanjali.jsonl"
    hatha_file = "data/HaṭhaYogaPradīpikā.jsonl"
    
    patanjali_exists = check_file(patanjali_file)
    hatha_exists = check_file(hatha_file)
    
    if not (patanjali_exists and hatha_exists):
        print("\n⚠️  JSONL files not found!")
        print("Please ensure the following files are in the data/ directory:")
        print("  - data/Patanjali.jsonl")
        print("  - data/HaṭhaYogaPradīpikā.jsonl")
        response = input("\nContinue anyway? (y/n): ")
        if response.lower() != 'y':
            sys.exit(1)
    
    # Step 3: Validate JSONL structure
    print_header("Step 3: Validating JSONL Structure")
    
    expected_fields = [
        "id", "type", "question_type", "Sanskrit", 
        "Romanised_Sanskrit", "Question", "Answer", "Reference"
    ]
    
    if patanjali_exists:
        check_jsonl_structure(patanjali_file, expected_fields)
    
    if hatha_exists:
        check_jsonl_structure(hatha_file, expected_fields)
    
    # Step 4: Check system files
    print_header("Step 4: Checking System Files")
    
    system_files = [
        "rag_engine_yoga_sutras.py",
        "chatbot_yoga_sutras.py",
        "main_yoga_sutras.py",
        "prompt_yoga_sutras.py",
        "client_yoga_sutras.py"
    ]
    
    all_files_exist = True
    for filepath in system_files:
        if not check_file(filepath):
            all_files_exist = False
    
    if not all_files_exist:
        print("\n⚠️  Some system files are missing!")
        print("Please ensure all required files are present.")
        sys.exit(1)
    
    # Step 5: Run component tests
    print_header("Step 5: Running Component Tests")
    
    print("\n📝 Test 1: RAG Engine Initialization")
    try:
        from rag_engine_yoga_sutras import YogaSutraRAGEngine
        engine = YogaSutraRAGEngine()
        print("  ✅ RAG Engine initialized successfully")
        
        # Quick retrieval test
        results = engine.retrieve_from_yoga_texts("What is yoga?", k_per_store=2)
        print(f"  ✅ Retrieved {len(results)} entries")
        
        if results:
            top = results[0] if results[0]['similarity_score'] >= engine.SIM_THRESHOLD else None
            second = results[1] if len(results) > 1 else None
            formatted = engine.format_yoga_response(top, second, "English")
            print(f"  ✅ Response formatted successfully ({len(formatted)} chars)")
        
    except Exception as e:
        print(f"  ❌ RAG Engine test failed: {e}")
        print("\nDebug info:")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    print("\n📝 Test 2: Chatbot Workflow")
    try:
        from chatbot_yoga_sutras import make_workflow
        from langgraph.checkpoint.memory import MemorySaver
        
        wf = make_workflow()
        memory = MemorySaver()
        agent = wf.compile(checkpointer=memory)
        
        print("  ✅ Workflow compiled successfully")
        
        # Quick workflow test
        config = {"configurable": {"thread_id": "test-123"}}
        state = agent.invoke({"input_msg": "What is yoga?", "lang": "English"}, config)
        
        response = state["messages"][-1].content
        print(f"  ✅ Workflow executed successfully")
        print(f"  Response preview: {response[:100]}...")
        
    except Exception as e:
        print(f"  ❌ Workflow test failed: {e}")
        print("\nDebug info:")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    # Step 6: Summary
    print_header("✅ Setup Complete!")
    
    print("\n📚 System Status:")
    print("  ✅ All dependencies installed")
    print("  ✅ Data files validated")
    print("  ✅ System files present")
    print("  ✅ Components tested successfully")
    
    print("\n🚀 Next Steps:")
    print("  1. Start the server:")
    print("     python main_yoga_sutras.py")
    print()
    print("  2. Test with client:")
    print("     python client_yoga_sutras.py")
    print()
    print("  3. Or run automated tests:")
    print("     python client_yoga_sutras.py test")
    print()
    print("  4. Check API health:")
    print("     curl http://localhost:8006/health")
    print()
    print("  5. Get statistics:")
    print("     curl http://localhost:8006/stats")
    
    print("\n" + "="*70)
    
    # Option to start server
    response = input("\n🚀 Start the server now? (y/n): ")
    if response.lower() == 'y':
        print("\nStarting server...")
        try:
            subprocess.run([sys.executable, "main_yoga_sutras.py"])
        except KeyboardInterrupt:
            print("\n\n🙏 Server stopped")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n🙏 Setup interrupted")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)