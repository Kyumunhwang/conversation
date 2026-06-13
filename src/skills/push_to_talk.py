import time
import queue
import threading
import sys
import os
import sounddevice as sd
import numpy as np

class PushToTalkSkill:
    def __init__(self, sample_rate=44100):
        self.stt_queue = queue.Queue()
        self.ai_speaking = threading.Event()
        self.interrupt_event = threading.Event()
        self.sample_rate = sample_rate

    def start_listening(self):
        print(f"\n[Hardware] Push-To-Talk initialized (Sample Rate: {self.sample_rate}Hz)")
        threading.Thread(target=self._ptt_loop, daemon=True).start()

    def stop_listening(self):
        pass # daemon thread will exit
        
    def _ptt_loop(self):
        while True:
            try:
                # Wait for user to press ENTER to start
                cmd = input("\n[Push-To-Talk] Press ENTER to START recording... (type 'quit' to exit)\n")
                if cmd.strip().lower() == 'quit':
                    os._exit(0)
                
                # If AI is speaking, interrupt it
                if self.ai_speaking.is_set():
                    self.interrupt_event.set()
                    
                print("🔴 RECORDING... Speak now! (Press ENTER to STOP)")
                
                q = queue.Queue()
                def callback(indata, frames, time, status):
                    q.put(indata.copy())
                    
                # We use 44100Hz because Logitech C525 strictly requires it
                stream = sd.InputStream(samplerate=self.sample_rate, channels=1, dtype='float32', callback=callback)
                with stream:
                    input() # Wait for ENTER to stop
                    
                print("✅ Recording Stopped! Processing...")
                
                chunks = []
                while not q.empty():
                    chunks.append(q.get())
                    
                if chunks:
                    audio_array = np.concatenate(chunks).flatten()
                    
                    # Pass the float32 array and the sample_rate directly to STT Queue
                    self.stt_queue.put((audio_array, self.sample_rate))
                    
            except Exception as e:
                print(f"[PTT Error] {e}")
                time.sleep(1)
