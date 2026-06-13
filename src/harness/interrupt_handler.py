import threading
import queue
import sounddevice as sd
import numpy as np

class InterruptibleAudioPlayer(threading.Thread):
    def __init__(self, sample_rate=24000):
        super().__init__()
        self.sample_rate = sample_rate
        self.audio_queue = queue.Queue()
        self.interrupt_event = threading.Event()
        self.daemon = True
        self._stop_event = threading.Event()
        self.stream = None

    def enqueue_audio(self, audio_chunk: np.ndarray):
        if not self.interrupt_event.is_set():
            self.audio_queue.put(audio_chunk)

    def run(self):
        self.stream = sd.OutputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype=np.float32
        )
        self.stream.start()

        while not self._stop_event.is_set():
            if self.interrupt_event.is_set():
                # Flush the queue
                while not self.audio_queue.empty():
                    try:
                        self.audio_queue.get_nowait()
                    except queue.Empty:
                        break
                
                # Stop the current audio if playing (we achieve this by writing zeroes or stopping the stream briefly)
                self.stream.stop()
                self.stream.start()
                
                self.interrupt_event.clear()

            try:
                # Wait for next chunk with a short timeout to periodically check interrupt_event
                chunk = self.audio_queue.get(timeout=0.1)
                
                # Write in small blocks to allow interruption
                block_size = 1600 # 100ms at 16kHz
                for i in range(0, len(chunk), block_size):
                    if self.interrupt_event.is_set():
                        break
                    block = chunk[i:i+block_size]
                    self.stream.write(block)

            except queue.Empty:
                continue
            except Exception as e:
                print(f"Audio Output Error: {e}")

    def stop(self):
        self._stop_event.set()
        if self.stream:
            self.stream.stop()
            self.stream.close()
