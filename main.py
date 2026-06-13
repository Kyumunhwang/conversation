import sys
import threading
import numpy as np
import asyncio
import edge_tts
import miniaudio
import io
import soundfile as sf
import speech_recognition as sr

from src.skills.audio_capture import AudioCaptureSkill
from src.orchestrator.pipeline import SessionManager, generate_llm_stream
from src.harness.interrupt_handler import InterruptibleAudioPlayer

async def speak_sentence(text, player, interrupt_event):
    """
    Use edge-tts to generate audio and decode it to PCM using miniaudio.
    """
    communicate = edge_tts.Communicate(text, "en-US-AriaNeural")
    try:
        mp3_bytes = bytearray()
        async for chunk in communicate.stream():
            if interrupt_event.is_set():
                break
            if chunk["type"] == "audio":
                mp3_bytes.extend(chunk["data"])
                
        if mp3_bytes and not interrupt_event.is_set():
            decoded = miniaudio.decode(
                bytes(mp3_bytes),
                output_format=miniaudio.SampleFormat.FLOAT32,
                nchannels=1,
                sample_rate=24000
            )
            audio_data = np.array(decoded.samples, dtype=np.float32)
            player.enqueue_audio(audio_data)
    except Exception as e:
        print(f"\n[TTS Error] {e}")

def speak_sentence_sync(text, player, interrupt_event):
    asyncio.run(speak_sentence(text, player, interrupt_event))

def main():
    print("Starting Local Voice Conversational Agent...")
    
    from src.skills.push_to_talk import PushToTalkSkill
    capture = PushToTalkSkill(sample_rate=44100)
    
    capture.ai_speaking = threading.Event()
    
    # edge-tts raw PCM format is 24kHz
    player = InterruptibleAudioPlayer(sample_rate=24000)
    session_manager = SessionManager(history_file="session_history.json", max_turns=5)
    
    # Set the Science Lesson / Ms. Leigh King context
    if not session_manager.get_history():
        system_prompt = (
            "You are an AI Science teacher working alongside an American teacher named Ms. Leigh King. "
            "Your goal is to teach Science in English to students. "
            "Keep your responses engaging, pedagogical, and concise. "
            "Speak natural English to avoid communication issues. "
            "Do not output markdown, as your text will be sent to a TTS engine."
        )
        session_manager.add_interaction("system", system_prompt)
    
    # Link VAD interrupt event to the audio player
    capture.interrupt_event = player.interrupt_event
    
    capture.start_listening()
    player.start()
    
    recognizer = sr.Recognizer()
    
    print("Agent is ready. VAD is actively listening...")
    
    try:
        while True:
            # We are waiting for user to speak
            capture.ai_speaking.clear()
            print("\n[Listening...] Please speak (say 'quit' to exit).")
            
            # Wait until user records audio via Push-To-Talk
            voice_data = capture.stt_queue.get()
            
            if isinstance(voice_data, tuple):
                voice_array, sr_rate = voice_data
            else:
                voice_array = voice_data
                sr_rate = 16000
            
            print("[Processing Speech...]")
            user_text = ""
            try:
                with io.BytesIO() as wav_io:
                    # Write to in-memory WAV file with the correct sample rate
                    sf.write(wav_io, voice_array, sr_rate, format='WAV', subtype='PCM_16')
                    wav_io.seek(0)
                    with sr.AudioFile(wav_io) as source:
                        audio_data = recognizer.record(source)
                
                user_text = recognizer.recognize_google(audio_data, language="en-US")
                print(f"You: {user_text}")
            except sr.UnknownValueError:
                print("[STT] Could not understand audio. Please try again.")
                continue
            except sr.RequestError as e:
                print(f"[STT API Error] {e}")
                continue
            except Exception as e:
                print(f"[Error] {e}")
                continue

            if user_text.strip().lower() in ['quit', 'exit']:
                break
                
            # AI is starting to generate & speak
            capture.ai_speaking.set()
                
            print("\nAI: ", end="", flush=True)
            for sentence in generate_llm_stream(user_text, session_manager, model_name="gemma2:2b"):
                print(sentence, end=" ", flush=True)
                
                # If an interrupt happened, break generation
                if capture.interrupt_event.is_set():
                    print("\n[AI Interrupted by User!]")
                    break

                # Stream to edge-tts and play
                speak_sentence_sync(sentence, player, capture.interrupt_event)
                
            # Done speaking, clear flag
            capture.ai_speaking.clear()
            print("\n")
            
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        capture.stop_listening()
        player.stop()

if __name__ == "__main__":
    main()
