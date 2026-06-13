import time
import requests
import json
import sys

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "gemma2:2b"

def test_ollama_latency_and_streaming():
    print(f"Testing Ollama with model: {MODEL_NAME}")
    
    payload = {
        "model": MODEL_NAME,
        "prompt": "Say 'Hello, how can I teach Science today?'",
        "stream": True,
        "options": {
            "temperature": 0.4
        }
    }
    
    start_time = time.time()
    first_token_time = None
    full_response = ""
    
    try:
        with requests.post(OLLAMA_URL, json=payload, stream=True) as response:
            if response.status_code != 200:
                print(f"Error: API returned status code {response.status_code}")
                return False
                
            for line in response.iter_lines():
                if line:
                    if first_token_time is None:
                        first_token_time = time.time()
                        
                    data = json.loads(line)
                    if "response" in data:
                        chunk = data["response"]
                        full_response += chunk
                        print(chunk, end="", flush=True)
                        
                    if data.get("done"):
                        break
                        
    except requests.exceptions.ConnectionError:
        print("\nError: Could not connect to Ollama. Is it running?")
        return False
        
    print("\n")
    
    if first_token_time:
        ttft = (first_token_time - start_time) * 1000
        print(f"Time To First Token (TTFT): {ttft:.2f} ms")
        if ttft <= 200:
            print("[PASS] Latency is within the 200ms threshold.")
            return True
        else:
            print(f"[FAIL] Latency ({ttft:.2f}ms) exceeds the 200ms threshold.")
            # Note: Depending on local hardware, initial cold start might exceed 200ms.
            return False
    else:
        print("[FAIL] No tokens received.")
        return False

if __name__ == "__main__":
    success = test_ollama_latency_and_streaming()
    sys.exit(0 if success else 1)
