import os
import time
import queue
import threading
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import miniaudio
import numpy as np

class VoiceRecorderHandler(FileSystemEventHandler):
    def __init__(self, callback):
        self.callback = callback
        self.processed_files = set()

    def on_created(self, event):
        self._handle_event(event)

    def on_modified(self, event):
        self._handle_event(event)

    def _handle_event(self, event):
        if event.is_directory:
            return
        if not event.src_path.lower().endswith(('.m4a', '.mp4', '.wav')):
            return
            
        # Voice recorder is writing. Let's start a thread to wait for it to finish.
        if event.src_path not in self.processed_files:
            self.processed_files.add(event.src_path)
            threading.Thread(target=self._wait_and_process, args=(event.src_path,), daemon=True).start()
            
    def _wait_and_process(self, filepath):
        # Wait until we can open the file exclusively (meaning recording is finished)
        while True:
            try:
                # Try to open the file in append mode. This fails if it's locked by another process
                with open(filepath, 'a'):
                    pass
                break 
            except PermissionError:
                time.sleep(0.5) # Still recording
            except FileNotFoundError:
                return # File deleted before it was finished
                
        # File is ready
        self.callback(filepath)


class FolderWatcherSkill:
    def __init__(self):
        self.stt_queue = queue.Queue()
        self.ai_speaking = threading.Event()
        self.interrupt_event = threading.Event()
        self.speech_detected_callback = None
        
        self.docs_path = os.path.join(os.path.expanduser('~'), 'Documents')
        self.watch_folder = self.docs_path # Watch entire Documents recursively
            
        self.observer = Observer()
        self.handler = VoiceRecorderHandler(self._process_file)
        self.observer.schedule(self.handler, self.watch_folder, recursive=True)

    def start_listening(self):
        print(f"\n[Hardware] Monitoring All Folders in: {self.watch_folder}")
        print("[Listening...] Please use Windows Voice Recorder (음성 녹음기) to record your voice.")
        print("             (AI will automatically respond when you stop the recording)")
        self.observer.start()
        
    def stop_listening(self):
        self.observer.stop()
        self.observer.join()
        
    def _process_file(self, filepath):
        filename = os.path.basename(filepath)
        print(f"\n[Folder Watcher] New recording finished: {filename}. Processing...")
        
        safe_path = "temp_voice.m4a"
        
        # Decode M4A/WAV to 16000Hz float32 array
        try:
            # Copy to an ASCII-only path to bypass miniaudio's Unicode filepath bugs
            import shutil
            shutil.copy(filepath, safe_path)
                
            decoded = miniaudio.decode_file(
                safe_path, 
                output_format=miniaudio.SampleFormat.FLOAT32, 
                nchannels=1, 
                sample_rate=16000
            )
            audio_array = np.frombuffer(decoded.samples, dtype=np.float32)
            
            # If AI is speaking, interrupt it
            if self.ai_speaking.is_set():
                self.interrupt_event.set()
                if self.speech_detected_callback:
                    # Provide first chunk of audio to the callback
                    self.speech_detected_callback(audio_array[:512], 1.0)
                    
            # Send full audio to STT queue
            self.stt_queue.put(audio_array)
            
            # Clean up the file so the folder doesn't get infinitely large
            # time.sleep(1)
            # os.remove(filepath)
            # We'll leave it there for now so user can see it works
            
        except Exception as e:
            print(f"\n[Folder Watcher Error] Failed to decode audio: {e}")
        finally:
            if os.path.exists(safe_path):
                try:
                    os.remove(safe_path)
                except:
                    pass
