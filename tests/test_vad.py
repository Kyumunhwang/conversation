import time
import numpy as np
import sys
import os

# Add src to Python path so we can import skills
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from src.skills.audio_capture import AudioCaptureSkill

def test_vad_latency():
    print("Initializing AudioCaptureSkill...")
    capture = AudioCaptureSkill()
    
    # Generate mock silence
    print("Testing with silence...")
    silence_chunk = np.zeros(512, dtype=np.float32)
    is_speech_silence, prob_silence = capture.process_chunk(silence_chunk)
    assert not is_speech_silence, f"Expected silence, but got speech (prob: {prob_silence})"
    
    # Generate mock speech (sine wave, relatively high amplitude)
    print("Testing with mock speech (sine wave)...")
    t = np.linspace(0, 512 / 16000, 512, endpoint=False)
    # A combination of frequencies to simulate voice-like energy
    mock_speech_chunk = (0.5 * np.sin(2 * np.pi * 300 * t) + 0.5 * np.sin(2 * np.pi * 1500 * t)).astype(np.float32)
    
    # Measure latency
    start_time = time.time()
    is_speech_mock, prob_mock = capture.process_chunk(mock_speech_chunk)
    end_time = time.time()
    
    latency_ms = (end_time - start_time) * 1000
    print(f"VAD Latency: {latency_ms:.2f} ms")
    print(f"Speech Probability: {prob_mock:.4f}")
    
    if latency_ms <= 50:
        print("[PASS] Latency is within 50ms threshold.")
        return True
    else:
        print(f"[FAIL] Latency ({latency_ms:.2f}ms) exceeds 50ms threshold.")
        return False

if __name__ == "__main__":
    success = test_vad_latency()
    sys.exit(0 if success else 1)
