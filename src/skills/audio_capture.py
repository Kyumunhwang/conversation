import os
import urllib.request
import numpy as np
import onnxruntime as ort
import sounddevice as sd
import threading
import queue

class AudioCaptureSkill:
    def __init__(self, sample_rate=16000, frame_size=512, vad_threshold=0.2, gain=15.0):
        import sounddevice as sd
        device_info = sd.query_devices(sd.default.device[0])
        self.native_sr = int(device_info['default_samplerate'])
        self.sample_rate = sample_rate
        self.target_frame_size = frame_size
        self.native_frame_size = int(self.native_sr * (frame_size / sample_rate))
        self.vad_threshold = vad_threshold
        self.gain = gain
        
        self.model_path = os.path.join(os.path.dirname(__file__), "silero_vad.onnx")
        self._ensure_model_exists()
        
        # Initialize ONNX session
        self.session = ort.InferenceSession(self.model_path)
        self.state = np.zeros((2, 1, 128), dtype=np.float32)
        
        self.is_listening = False
        self.stream = None
        self.interrupt_event = threading.Event()
        self.ai_speaking = threading.Event()
        self.stt_queue = queue.Queue()
        self.voice_buffer = []
        self.silence_frames = 0
        
        self.speech_detected_callback = None

    def _ensure_model_exists(self):
        if not os.path.exists(self.model_path):
            print("Downloading Silero VAD ONNX model...")
            url = "https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx"
            urllib.request.urlretrieve(url, self.model_path)
            print("Download complete.")

    def process_chunk(self, audio_chunk):
        """
        Process a numpy array chunk of audio (1D, float32)
        Returns: is_speech (bool), probability (float)
        """
        # Ensure exactly 512 samples for Silero VAD
        if len(audio_chunk) < 512:
            audio_chunk = np.pad(audio_chunk, (0, 512 - len(audio_chunk)))
        elif len(audio_chunk) > 512:
            audio_chunk = audio_chunk[:512]
            
        input_data = audio_chunk.reshape(1, -1).astype(np.float32)
        sr_tensor = np.array([self.sample_rate], dtype=np.int64)
        
        ort_inputs = {
            'input': input_data,
            'sr': sr_tensor,
            'state': self.state
        }
        
        ort_outs = self.session.run(None, ort_inputs)
        out, self.state = ort_outs
        
        prob = float(out[0][0])
        is_speech = prob > self.vad_threshold
        return is_speech, prob

    def audio_callback(self, indata, frames, time_info, status):
        try:
            if status:
                print(status)
                
            audio_chunk = indata[:, 0]  # Take first channel
            
            # Resample native audio (e.g. 44100Hz) to 16000Hz
            orig_x = np.arange(len(audio_chunk))
            target_x = np.linspace(0, len(audio_chunk) - 1, self.target_frame_size)
            resampled_chunk = np.interp(target_x, orig_x, audio_chunk).astype(np.float32)
            
            # Remove DC Offset (crucial for webcams)
            resampled_chunk = resampled_chunk - np.mean(resampled_chunk)
            
            # Apply Software Gain for quiet webcams
            resampled_chunk = np.clip(resampled_chunk * self.gain, -1.0, 1.0)
            
            is_speech, prob = self.process_chunk(resampled_chunk)
            
            if self.ai_speaking.is_set():
                if is_speech:
                    # If AI is currently speaking, we should trigger the interrupt
                    self.interrupt_event.set()
                    if self.speech_detected_callback:
                        self.speech_detected_callback(resampled_chunk, prob)
            else:
                # AI is silent, record user's voice
                if is_speech:
                    if len(self.voice_buffer) == 0:
                        print("\r[VAD] Speech detected... listening", end="", flush=True)
                    self.voice_buffer.append(resampled_chunk.copy())
                    self.silence_frames = 0
                else:
                    if len(self.voice_buffer) > 0:
                        self.voice_buffer.append(audio_chunk.copy())
                        self.silence_frames += 1
                        if self.silence_frames % 15 == 0:
                            print(".", end="", flush=True)
                            
                        # 1.5 seconds of silence at 16000Hz / 512 = approx 47 frames
                        if self.silence_frames > int((16000 / self.frame_size) * 1.5):
                            print("\n[VAD] Speech ended. Sending to STT...")
                            full_audio = np.concatenate(self.voice_buffer)
                            self.stt_queue.put(full_audio)
                            self.voice_buffer = []
                            self.silence_frames = 0
        except Exception as e:
            print(f"\n[VAD Callback Error] {e}", flush=True)

    def start_listening(self):
        self.is_listening = True
        import sounddevice as sd
        self.stream = sd.InputStream(
            samplerate=self.native_sr,
            channels=1,
            blocksize=self.native_frame_size,
            dtype=np.float32,
            callback=self.audio_callback
        )
        self.stream.start()

    def stop_listening(self):
        self.is_listening = False
        if self.stream:
            self.stream.stop()
            self.stream.close()

if __name__ == "__main__":
    # Simple manual test
    capture = AudioCaptureSkill()
    capture.start_listening()
    print("Listening... Press Ctrl+C to stop.")
    try:
        import time
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        capture.stop_listening()
