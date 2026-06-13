import time
import sys
import os
import json

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from src.orchestrator.pipeline import SentenceTokenizer, SessionManager

def test_tokenizer():
    tokenizer = SentenceTokenizer()
    chunks = ["Hello", " there!", " How", " are you", " today?", " I am ", "fine."]
    
    results = []
    start_time = time.time()
    for chunk in chunks:
        sentences = tokenizer.process_chunk(chunk)
        results.extend(sentences)
    end_time = time.time()
    
    latency_ms = (end_time - start_time) * 1000
    print(f"Tokenizer processed chunks in {latency_ms:.2f} ms")
    
    expected = ["Hello there!", "How are you today?", "I am fine."]
    assert results == expected, f"Expected {expected}, got {results}"
    if latency_ms > 5.0:
        print(f"[FAIL] Tokenizer latency ({latency_ms:.2f}ms) exceeds 5ms threshold.")
        return False
    return True

def test_session_manager():
    history_file = "test_history.json"
    if os.path.exists(history_file):
        os.remove(history_file)
        
    manager = SessionManager(history_file=history_file, max_turns=2)
    manager.add_interaction("system", "You are a teacher.")
    manager.add_interaction("user", "Hello 1")
    manager.add_interaction("assistant", "Hi 1")
    manager.add_interaction("user", "Hello 2")
    manager.add_interaction("assistant", "Hi 2")
    manager.add_interaction("user", "Hello 3")
    manager.add_interaction("assistant", "Hi 3")
    
    history = manager.get_history()
    # Expect system + last 4 interactions (max_turns=2 pairs)
    assert len(history) == 5, f"Expected 5 messages after compaction, got {len(history)}"
    assert history[0]["role"] == "system"
    assert history[1]["content"] == "Hello 2"
    
    assert os.path.exists(history_file), "History file was not created"
    print("[PASS] Session manager writes and compacts history correctly.")
    return True

if __name__ == "__main__":
    t_pass = test_tokenizer()
    s_pass = test_session_manager()
    sys.exit(0 if (t_pass and s_pass) else 1)
