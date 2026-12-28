#!/usr/bin/env python3
"""
English TTS Debugging Script
Systematically checks all components required for English TTS
"""

import requests
import base64
import sys
import os
import time
from pathlib import Path

# ANSI color codes
class Colors:
    BLUE = '\033[0;34m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    RED = '\033[0;31m'
    NC = '\033[0m'

def print_step(msg):
    print(f"{Colors.BLUE}==>{Colors.NC} {msg}")

def print_success(msg):
    print(f"{Colors.GREEN}✓{Colors.NC} {msg}")

def print_error(msg):
    print(f"{Colors.RED}✗{Colors.NC} {msg}")

def print_warning(msg):
    print(f"{Colors.YELLOW}⚠{Colors.NC} {msg}")

def print_section(msg):
    print(f"\n{Colors.BLUE}{'='*70}")
    print(f"  {msg}")
    print(f"{'='*70}{Colors.NC}\n")

# Step 1: Check reference audio file
def check_reference_audio():
    print_section("Step 1: Checking Reference Audio File")
    
    audio_file = 'Mar_F_Eng_Day11_018.wav'
    
    if not os.path.exists(audio_file):
        print_error(f"Reference audio file NOT found: {audio_file}")
        print("\n  This file is required for English TTS.")
        print("  Please ensure Mar_F_Eng_Day11_018.wav is in the current directory.")
        return False
    
    file_size = os.path.getsize(audio_file)
    print_success(f"Reference audio found: {audio_file}")
    print(f"  File size: {file_size:,} bytes ({file_size/1024:.2f} KB)")
    
    if file_size < 1000:
        print_warning("File seems too small, might be corrupted")
        return False
    
    return True

# Step 2: Check base64 file
def check_base64_file():
    print_section("Step 2: Checking Base64 Encoded File")
    
    base64_file = 'harvard_base_64.txt'
    
    if not os.path.exists(base64_file):
        print_error(f"Base64 file NOT found: {base64_file}")
        print("\n  Run: python3 prepare_ref_audio.py")
        return False, None
    
    with open(base64_file, 'r') as f:
        content = f.read().strip()
    
    print_success(f"Base64 file found: {base64_file}")
    print(f"  Content length: {len(content):,} characters")
    
    if len(content) < 1000:
        print_error("Base64 content seems too short")
        print("\n  The file might be corrupted.")
        print("  Run: python3 prepare_ref_audio.py")
        return False, None
    
    # Verify it's valid base64
    try:
        decoded = base64.b64decode(content)
        print_success(f"Base64 is valid (decoded to {len(decoded):,} bytes)")
        return True, content
    except Exception as e:
        print_error(f"Base64 is invalid: {e}")
        return False, None

# Step 3: Test ngrok endpoint connectivity
def check_ngrok_endpoint():
    print_section("Step 3: Checking Ngrok Endpoint Connectivity")
    
    endpoint = "https://800ed9a6a87b.ngrok-free.app"
    
    print(f"Testing endpoint: {endpoint}")
    
    try:
        response = requests.get(endpoint, timeout=10)
        print_success(f"Ngrok endpoint is reachable (status: {response.status_code})")
        return True
    except requests.exceptions.Timeout:
        print_error("Connection timed out after 10 seconds")
        print("\n  Possible issues:")
        print("  - Ngrok tunnel is down")
        print("  - Server not responding")
        return False
    except requests.exceptions.ConnectionError:
        print_error("Could not connect to ngrok endpoint")
        print("\n  Possible issues:")
        print("  - Ngrok tunnel is not running")
        print("  - URL has changed")
        print("  - No internet connection")
        print("\n  Check ngrok status:")
        print("  1. Is ngrok running?")
        print("  2. Has the URL changed?")
        print("  3. Update URL in whatsapp_bot_updated.js if needed")
        return False
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        return False

# Step 4: Test TTS API with minimal payload
def test_tts_api_minimal(ref_audio_base64):
    print_section("Step 4: Testing TTS API with Minimal Payload")
    
    if not ref_audio_base64:
        print_warning("Skipping - no base64 audio available")
        return False
    
    endpoint = "https://800ed9a6a87b.ngrok-free.app/v1/tts"
    
    # Minimal test payload
    payload = {
        "ref_audio_base64": ref_audio_base64,
        "ref_text": "This needs to be according to International agreements.",
        "gen_text": "Hello world"
    }
    
    print("Sending minimal test request...")
    print(f"  Endpoint: {endpoint}?lang=en")
    print(f"  Gen text: 'Hello world'")
    print(f"  Ref audio size: {len(ref_audio_base64):,} chars")
    
    try:
        start_time = time.time()
        
        response = requests.post(
            endpoint,
            params={"lang": "en"},
            json=payload,
            timeout=60
        )
        
        elapsed = time.time() - start_time
        
        print(f"\n  Response received in {elapsed:.2f} seconds")
        print(f"  Status code: {response.status_code}")
        
        if response.status_code == 200:
            print_success("TTS API responded successfully")
            
            try:
                json_response = response.json()
                
                if "audio_base64" in json_response:
                    audio_base64 = json_response["audio_base64"]
                    audio_bytes = base64.b64decode(audio_base64)
                    
                    print_success(f"Received audio: {len(audio_bytes):,} bytes")
                    
                    # Save test output
                    output_file = "debug_english_tts_output.wav"
                    with open(output_file, "wb") as f:
                        f.write(audio_bytes)
                    
                    print_success(f"Saved test audio to: {output_file}")
                    print("\n  ✓ English TTS is WORKING!")
                    return True
                else:
                    print_error("Response missing 'audio_base64' field")
                    print(f"\n  Response keys: {list(json_response.keys())}")
                    print(f"  Response: {json_response}")
                    return False
                    
            except Exception as e:
                print_error(f"Failed to parse response: {e}")
                print(f"\n  Raw response: {response.text[:500]}")
                return False
        else:
            print_error(f"TTS API returned error status: {response.status_code}")
            print(f"\n  Response: {response.text[:500]}")
            return False
            
    except requests.exceptions.Timeout:
        print_error("Request timed out after 60 seconds")
        print("\n  TTS generation is taking too long")
        print("  This might indicate a server issue")
        return False
    except Exception as e:
        print_error(f"Request failed: {e}")
        return False

# Step 5: Test with longer text
def test_tts_api_long(ref_audio_base64):
    print_section("Step 5: Testing TTS API with Longer Text")
    
    if not ref_audio_base64:
        print_warning("Skipping - no base64 audio available")
        return False
    
    endpoint = "https://800ed9a6a87b.ngrok-free.app/v1/tts"
    
    # Longer test text
    long_text = "This is a longer test sentence to verify that the English text to speech system can handle multiple words and generate natural sounding audio output."
    
    payload = {
        "ref_audio_base64": ref_audio_base64,
        "ref_text": "This needs to be according to International agreements.",
        "gen_text": long_text
    }
    
    print("Sending longer text request...")
    print(f"  Gen text length: {len(long_text)} chars")
    
    try:
        start_time = time.time()
        
        response = requests.post(
            endpoint,
            params={"lang": "en"},
            json=payload,
            timeout=60
        )
        
        elapsed = time.time() - start_time
        
        if response.status_code == 200:
            json_response = response.json()
            
            if "audio_base64" in json_response:
                audio_bytes = base64.b64decode(json_response["audio_base64"])
                print_success(f"Longer text test passed ({elapsed:.2f}s, {len(audio_bytes):,} bytes)")
                return True
            else:
                print_error("Response missing audio_base64")
                return False
        else:
            print_error(f"Failed with status {response.status_code}")
            return False
            
    except Exception as e:
        print_error(f"Test failed: {e}")
        return False

# Step 6: Check Node.js bot configuration
def check_nodejs_config():
    print_section("Step 6: Checking Node.js Bot Configuration")
    
    bot_file = '../index.js'
    
    if not os.path.exists(bot_file):
        print_error(f"Bot file not found: {bot_file}")
        return False
    
    with open(bot_file, 'r') as f:
        content = f.read()
    
    print_success(f"Bot file found: {bot_file}")
    
    # Check for key configurations
    checks = [
        ("REF_AUDIO_ENGLISH_BASE64", "English reference audio loading"),
        ("preprocessTextForTTS", "Text preprocessing function"),
        ("getTTSAudio", "TTS generation function"),
        ("ttsEndpoint", "TTS endpoint configuration"),
    ]
    
    all_found = True
    for key, description in checks:
        if key in content:
            print_success(f"{description} found")
        else:
            print_error(f"{description} NOT found (missing: {key})")
            all_found = False
    
    return all_found

# Main execution
def main():
    print(f"{Colors.BLUE}")
    print("=" * 70)
    print("           English TTS Debugging Script")
    print("=" * 70)
    print(f"{Colors.NC}\n")
    
    results = {}
    ref_audio_base64 = 'harvard_base_64.txt'
    
    # Run all checks
    results['Reference Audio File'] = check_reference_audio()
    
    base64_ok, ref_audio_base64 = check_base64_file()
    results['Base64 File'] = base64_ok
    
    results['Ngrok Endpoint'] = check_ngrok_endpoint()
    
    if ref_audio_base64:
        results['TTS API (minimal)'] = test_tts_api_minimal(ref_audio_base64)
        results['TTS API (longer)'] = test_tts_api_long(ref_audio_base64)
    else:
        results['TTS API (minimal)'] = False
        results['TTS API (longer)'] = False
    
    results['Node.js Config'] = check_nodejs_config()
    
    # Summary
    print_section("Diagnostic Summary")
    
    passed = 0
    failed = 0
    
    for test_name, passed_test in results.items():
        if passed_test:
            print(f"{Colors.GREEN}✓{Colors.NC} {test_name}")
            passed += 1
        else:
            print(f"{Colors.RED}✗{Colors.NC} {test_name}")
            failed += 1
    
    print(f"\n{Colors.BLUE}Results: {passed}/{len(results)} checks passed{Colors.NC}\n")
    
    # Recommendations
    if failed > 0:
        print_section("Recommended Actions")
        
        if not results.get('Reference Audio File'):
            print(f"{Colors.YELLOW}1.{Colors.NC} Obtain Mar_F_Eng_Day11_018.wav file")
            print("   This is the English reference audio required for TTS")
        
        if not results.get('Base64 File'):
            print(f"{Colors.YELLOW}2.{Colors.NC} Generate base64 file:")
            print("   python3 prepare_ref_audio.py")
        
        if not results.get('Ngrok Endpoint'):
            print(f"{Colors.YELLOW}3.{Colors.NC} Check ngrok tunnel:")
            print("   - Verify ngrok is running")
            print("   - Check if URL has changed")
            print("   - Update URL in whatsapp_bot_updated.js if needed")
        
        if not results.get('TTS API (minimal)'):
            print(f"{Colors.YELLOW}4.{Colors.NC} TTS API issues:")
            print("   - Check TTS server logs")
            print("   - Verify API is running")
            print("   - Test manually with curl")
        
        if not results.get('Node.js Config'):
            print(f"{Colors.YELLOW}5.{Colors.NC} Check bot configuration:")
            print("   - Verify whatsapp_bot_updated.js has all required functions")
            print("   - Check for syntax errors: node -c whatsapp_bot_updated.js")
    else:
        print(f"\n{Colors.GREEN}✓ All checks passed!{Colors.NC}")
        print(f"\n{Colors.BLUE}English TTS should be working.{Colors.NC}")
        print("\nIf you're still experiencing issues:")
        print("1. Check bot logs for errors")
        print("2. Verify text preprocessing isn't removing all content")
        print("3. Test with: node test_preprocessing.js 'Test message'")
    
    print()
    return 0 if failed == 0 else 1

if __name__ == "__main__":
    sys.exit(main())