import json
import os
import requests

class SentenceTokenizer:
    def __init__(self):
        self.buffer = ""
        self.punctuation = ['.', '?', '!', '\n']

    def process_chunk(self, chunk: str):
        """
        Takes a string chunk from the LLM stream, adds it to the buffer,
        and returns a list of complete sentences if any punctuation is hit.
        """
        self.buffer += chunk
        sentences = []
        
        while True:
            # Find the earliest punctuation mark
            earliest_idx = -1
            for p in self.punctuation:
                idx = self.buffer.find(p)
                if idx != -1:
                    if earliest_idx == -1 or idx < earliest_idx:
                        earliest_idx = idx
                        
            if earliest_idx != -1:
                # Extract the sentence including the punctuation
                sentence = self.buffer[:earliest_idx+1].strip()
                if sentence:
                    sentences.append(sentence)
                self.buffer = self.buffer[earliest_idx+1:]
            else:
                break
                
        return sentences

class SessionManager:
    def __init__(self, history_file="session_history.json", max_turns=5):
        self.history_file = os.path.join(os.path.dirname(__file__), '..', '..', history_file)
        self.max_turns = max_turns
        self.history = self._load_history()

    def _load_history(self):
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except json.JSONDecodeError:
                return []
        return []

    def _save_history(self):
        os.makedirs(os.path.dirname(os.path.abspath(self.history_file)), exist_ok=True)
        with open(self.history_file, 'w', encoding='utf-8') as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)

    def add_interaction(self, role: str, content: str):
        self.history.append({"role": role, "content": content})
        self._save_history()
        self._check_compaction()

    def _check_compaction(self):
        # Basic compaction: if we exceed max_turns, keep the first (system prompt) and the last N turns.
        if len(self.history) > self.max_turns * 2 + 1:  # +1 for system prompt
            system_prompt = [msg for msg in self.history if msg["role"] == "system"]
            recent_history = self.history[-(self.max_turns * 2):]
            self.history = system_prompt + recent_history
            self._save_history()

    def get_history(self):
        return self.history

    def clear(self):
        self.history = []
        self._save_history()

def generate_llm_stream(prompt, session_manager, model_name="gemma2:2b"):
    session_manager.add_interaction("user", prompt)
    
    url = "http://localhost:11434/api/chat"
    payload = {
        "model": model_name,
        "messages": session_manager.get_history(),
        "stream": True
    }
    
    response = requests.post(url, json=payload, stream=True)
    full_reply = ""
    tokenizer = SentenceTokenizer()
    
    for line in response.iter_lines():
        if line:
            data = json.loads(line)
            if "message" in data and "content" in data["message"]:
                chunk = data["message"]["content"]
                full_reply += chunk
                
                # Extract sentences for TTS
                sentences = tokenizer.process_chunk(chunk)
                for sentence in sentences:
                    yield sentence
                    
            if data.get("done"):
                break
                
    # Flush remaining buffer
    if tokenizer.buffer.strip():
        yield tokenizer.buffer.strip()
        
    session_manager.add_interaction("assistant", full_reply)
