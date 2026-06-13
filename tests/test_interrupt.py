import time
import sys
import os
import threading
import numpy as np

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from src.harness.interrupt_handler import InterruptibleAudioPlayer

def test_interrupt():
    player = InterruptibleAudioPlayer(sample_rate=16000)
    player.start()
    
    # Generate mock 1s audio chunks
    t = np.linspace(0, 1.0, 16000, endpoint=False)
    chunk1 = (0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    chunk2 = (0.5 * np.sin(2 * np.pi * 880 * t)).astype(np.float32)
    
    player.enqueue_audio(chunk1)
    player.enqueue_audio(chunk2)
    
    # Wait a tiny bit then trigger interrupt
    time.sleep(0.5)
    print("Triggering Interrupt...")
    player.interrupt_event.set()
    
    # Wait to let thread clear the queue
    time.sleep(0.5)
    
    if not player.audio_queue.empty():
        print("[FAIL] Queue was not cleared.")
        player.stop()
        return False
        
    print("[PASS] Interrupt cleared the queue successfully and avoided deadlock.")
    player.stop()
    return True

if __name__ == "__main__":
    success = test_interrupt()
    sys.exit(0 if success else 1)
