import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch

# Ensure app is importable
sys.path.append(os.getcwd())

from app.services.chat_service import ChatService

async def test_chat_integration():
    print("--- Testing Chat Service with TTS Integration ---")
    
    # Mock the RAG response
    mock_rag_response = "Hello, this is a test response from the RAG system."
    
    # Patch call_rag to avoid actual backend call
    with patch.object(ChatService, 'call_rag', new_callable=AsyncMock) as mock_call_rag:
        mock_call_rag.return_value = mock_rag_response
        
        service = ChatService()
        client_id = "test-client-id"
        language = "eng"
        
        print(f"Simulating chat with message: 'test message'")
        result = await service.handle_chat("test message", client_id, language)
        
        print(f"Chat Response Text: {result.get('text')}")
        
        if result.get("audio_base64"):
            print(f"SUCCESS: Received audio_base64 in response (length: {len(result['audio_base64'])})")
        else:
            print("FAILURE: No audio_base64 in response.")
            # If failed, let's try to debug why by calling TTS directly with the same text
            print("Debugging: Calling TTS directly with the same text...")
            try:
                from app.services.tts_service import get_tts_base64
                audio = await get_tts_base64(mock_rag_response, language)
                if audio:
                    print(f"Direct TTS call SUCCEEDED (length: {len(audio)})")
                else:
                    print("Direct TTS call FAILED")
            except Exception as e:
                print(f"Direct TTS call EXCEPTION: {e}")

if __name__ == "__main__":
    asyncio.run(test_chat_integration())
