import httpx
import asyncio

async def test_backend():
    url = "http://10.8.1.100:8006/chat/"
    
    # Test 1: "eng"
    print("Testing 'eng'...")
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, data={"input": "Hello", "session_id": "test_script_1", "lang": "eng"})
            print(f"Status: {resp.status_code}")
            print(f"Response: {resp.text[:200]}")
    except Exception as e:
        print(f"Error: {e}")

    # Test 2: "English"
    print("\nTesting 'English'...")
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, data={"input": "Hello", "session_id": "test_script_2", "lang": "English"})
            print(f"Status: {resp.status_code}")
            print(f"Response: {resp.text[:200]}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_backend())
