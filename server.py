import os
import io
import json
import base64
import requests
import asyncio
from fastapi import FastAPI, UploadFile, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import speech_recognition as sr
import edge_tts

app = FastAPI()

# Mount static files (HTML, CSS, JS)
app.mount("/static", StaticFiles(directory="static"), name="static")

# In-memory history (resets when server restarts)
# We will just maintain a single global history for the local user.
chat_history = []

@app.get("/")
async def get_index():
    # Clear history on page reload to act as a browser session
    global chat_history
    chat_history.clear()
    
    with open("static/index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.post("/api/chat")
async def chat_endpoint(
    audio_file: UploadFile,
    mode: str = Form(...),
    lesson_plan: str = Form("")
):
    global chat_history

    # 1. Process STT (Audio to Text)
    audio_bytes = await audio_file.read()
    recognizer = sr.Recognizer()
    try:
        with io.BytesIO(audio_bytes) as wav_io:
            with sr.AudioFile(wav_io) as source:
                audio_data = recognizer.record(source)
        user_text = recognizer.recognize_google(audio_data, language="en-US")
        print(f"User said: {user_text}")
    except sr.UnknownValueError:
        return {"user_text": "???", "feedback": "", "response": "Sorry, I couldn't understand that.", "audio_base64": ""}
    except Exception as e:
        print(f"STT Error: {e}")
        return {"user_text": "Error", "feedback": "", "response": "Error processing audio.", "audio_base64": ""}

    # 2. Build LLM Context and History
    if not chat_history:
        # Initialize System Prompt based on Mode
        if mode == "science":
            system_msg = (
                "You are an AI Science teacher working alongside an American teacher named Ms. Leigh King. "
                "Your goal is to teach Science in English to students. "
                f"The current lesson plan or topic is: '{lesson_plan}'.\n"
                "When the user speaks, you MUST output a JSON response containing two fields:\n"
                "1. 'feedback': Evaluate the user's English. Praise them if it's good, or correct any grammar/vocabulary mistakes.\n"
                "2. 'response': Your actual conversational response to their question or statement as a Science Teacher.\n"
                "Always output valid JSON."
            )
        else:
            system_msg = (
                "You are an AI American teacher named Ms. Leigh King. You are talking with your co-worker or a student. "
                "When the user speaks, you MUST output a JSON response containing two fields:\n"
                "1. 'feedback': Evaluate the user's English. Praise them if it's good, or correct any grammar/vocabulary mistakes.\n"
                "2. 'response': Your actual conversational response to their statement as Ms. Leigh King.\n"
                "Always output valid JSON."
            )
        chat_history.append({"role": "system", "content": system_msg})

    chat_history.append({"role": "user", "content": user_text})

    # 3. Call local Ollama LLM
    try:
        url = "http://localhost:11434/api/chat"
        payload = {
            "model": "gemma2:2b", # Ensure this matches the user's installed model
            "messages": chat_history,
            "stream": False,
            "format": "json" # Force JSON output if supported by Ollama
        }
        
        resp = requests.post(url, json=payload)
        resp_data = resp.json()
        llm_reply_str = resp_data["message"]["content"]
        
        # Parse JSON from LLM
        try:
            reply_json = json.loads(llm_reply_str)
            feedback = reply_json.get("feedback", "")
            response_text = reply_json.get("response", "")
        except json.JSONDecodeError:
            # Fallback if LLM failed to produce valid JSON
            feedback = "Could not parse feedback."
            response_text = llm_reply_str
            
        chat_history.append({"role": "assistant", "content": llm_reply_str})
        
    except Exception as e:
        print(f"LLM Error: {e}")
        feedback = ""
        response_text = "I'm having trouble connecting to my brain."

    # 4. Generate TTS for Response only (Edge-TTS)
    audio_base64 = ""
    try:
        communicate = edge_tts.Communicate(response_text, "en-US-AriaNeural")
        mp3_bytes = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                mp3_bytes.extend(chunk["data"])
        
        audio_base64 = base64.b64encode(mp3_bytes).decode("utf-8")
    except Exception as e:
        print(f"TTS Error: {e}")

    # 5. Return JSON to Frontend
    return {
        "user_text": user_text,
        "feedback": feedback,
        "response": response_text,
        "audio_base64": audio_base64
    }

if __name__ == "__main__":
    import uvicorn
    print("Starting Web Server at http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)
