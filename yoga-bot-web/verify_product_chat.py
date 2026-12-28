import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch

# Ensure app is importable
sys.path.append(os.getcwd())

from app.services.chat_service import ChatService

async def test_product_chat_integration():
    print("--- Testing Chat Service with Products Response ---")
    
    # Mock the RAG response with products
    # Assuming the format that extract_product_info expects
    # I need to see text_utils.py to know the exact format, 
    # but usually it involves JSON blocks or specific markers.
    # For now, I'll guess based on common patterns or wait to see text_utils.py
    # But I can see I'm calling view_file on text_utils.py in the same turn.
    # I will wait for the output of view_file before finalizing this script content? 
    # No, I have to provide content now.
    
    # Let's try a generic product format if I recall correctly from previous turns...
    # Actually, I'll use a simple text first to confirm it works, 
    # but to test the 'products' path, I need to know what triggers 'extract_product_info' to return products.
    # I'll use a placeholder and update it after I see text_utils.py if needed.
    # But wait, I can see the previous logic.
    
    # If I look at the previous `view_file` of `chat_service.py`, it imports `extract_product_info`.
    
    # I'll write a script that patches `extract_product_info` to return products,
    # avoiding the need to know the exact string format.
    
    mock_rag_response = "Here are some yoga mats."
    
    with patch('app.services.chat_service.extract_product_info') as mock_extract:
        # Mocking it to return a list of products and some text
        mock_extract.return_value = (
            [{"name": "Mat", "price": "100", "link": "url", "imageUrl": "img"}], 
            "Here is a mat for you."
        )
        
        # Patch call_rag
        with patch.object(ChatService, 'call_rag', new_callable=AsyncMock) as mock_call_rag:
            mock_call_rag.return_value = mock_rag_response
            
            service = ChatService()
            client_id = "test-client-id"
            language = "eng"
            
            print(f"Simulating chat that returns products...")
            result = await service.handle_chat("show me mats", client_id, language)
            
            print(f"Chat Response Text: {result.get('text')}")
            print(f"Products: {result.get('products')}")
            
            if result.get("audio_base64"):
                print(f"SUCCESS: Received audio_base64 with products.")
            else:
                print("FAILURE: No audio_base64 in response when products are present.")

if __name__ == "__main__":
    asyncio.run(test_product_chat_integration())
