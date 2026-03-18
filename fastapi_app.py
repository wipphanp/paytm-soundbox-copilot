from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os
import shutil
import uuid
import threading
import time
from dotenv import load_dotenv
from agent_orchestrator import app as agent_app
from voice_ux import VoiceUX
from langchain_core.messages import HumanMessage
import uvicorn
from mock_arms_api import app as api_app

load_dotenv()

app = FastAPI(title="Paytm Soundbox Copilot API")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize VoiceUX
ux = VoiceUX()

# Ensure temp directory exists
TEMP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "temp_audio")
os.makedirs(TEMP_DIR, exist_ok=True)

@app.post("/process-voice")
async def process_voice(file: UploadFile = File(...)):
    # Save uploaded file
    file_id = str(uuid.uuid4())
    filename = file.filename if file.filename else "unknown.wav"
    ext = os.path.splitext(filename)[1].lower()
    
    # Force .wav if it's coming from our frontend and might be missing an extension
    if not ext or ext == '.webm':
        ext = '.wav'
        
    audio_path = os.path.join(TEMP_DIR, f"{file_id}{ext}")
    
    with open(audio_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    print(f"Received file: {filename}, saved to: {audio_path}")
    
    # 1. STT
    try:
        query_text = ux.stt(audio_path)
        print(f"STT Result: {query_text}")
    except Exception as e:
        print(f"STT Exception: {e}")
        return JSONResponse(content={"error": "Audio processing failed. Please speak again."}, status_code=200)
    
    if "Maaf kijiye" in query_text or not query_text.strip():
        return JSONResponse(content={"error": query_text if query_text else "Voice not recognized"}, status_code=200)
    
    # 2. Agent Logic
    try:
        inputs = {"messages": [HumanMessage(content=query_text)]}
        result = agent_app.invoke(inputs)
        response_text = result.get("final_response", "Maaf kijiye, main samajh nahi paya.")
    except Exception as e:
        print(f"Agent Error: {e}")
        response_text = "Maaf kijiye, system mein kuch dikkat hai. Kripya baad mein koshish karein."
    
    # 3. TTS (Optional: could be moved to background if needed, but required for audio_url)
    response_audio_url = None
    try:
        # Optimization: TTS generation is typically fast enough for sequential,
        # but we use a unique ID for caching and concurrency
        response_audio_path = ux.tts(response_text)
        
        # Move response audio to a unique name in temp
        final_response_audio = os.path.join(TEMP_DIR, f"res_{file_id}.mp3")
        if response_audio_path and os.path.exists(response_audio_path):
            shutil.move(response_audio_path, final_response_audio)
            response_audio_url = f"/audio/{os.path.basename(final_response_audio)}"
    except Exception as e:
        print(f"TTS Error: {e}")
    
    # Fast return: the frontend can now play audio immediately
    return {
        "query": query_text,
        "response": response_text,
        "audio_url": response_audio_url
    }

@app.post("/process-text")
async def process_text(query: str = Form(...)):
    # 1. Agent Logic
    try:
        inputs = {"messages": [HumanMessage(content=query)]}
        result = agent_app.invoke(inputs)
        response_text = result.get("final_response", "Maaf kijiye, main samajh nahi paya.")
    except Exception as e:
        print(f"Agent Error: {e}")
        response_text = "Maaf kijiye, system mein kuch dikkat hai. Kripya baad mein koshish karein."
    
    # 2. TTS
    response_audio_url = None
    try:
        response_audio_path = ux.tts(response_text)
        
        file_id = str(uuid.uuid4())
        final_response_audio = os.path.join(TEMP_DIR, f"res_{file_id}.mp3")
        if response_audio_path and os.path.exists(response_audio_path):
            shutil.move(response_audio_path, final_response_audio)
            response_audio_url = f"/audio/{os.path.basename(final_response_audio)}"
    except Exception as e:
        print(f"TTS Error: {e}")
        
    return {
        "query": query,
        "response": response_text,
        "audio_url": response_audio_url
    }

@app.get("/audio/{filename}")
async def get_audio(filename: str):
    file_path = os.path.join(TEMP_DIR, filename)
    if os.path.exists(file_path):
        return FileResponse(file_path)
    return JSONResponse(content={"error": "File not found"}, status_code=404)

# Serve the frontend
@app.get("/")
async def read_index():
    return FileResponse("static/index.html")

# Create static directory if it doesn't exist
os.makedirs("static", exist_ok=True)

def run_mock_backend():
    uvicorn.run(api_app, host="0.0.0.0", port=8000)

if __name__ == "__main__":
    # Start the mock ARMS API in a separate thread
    api_thread = threading.Thread(target=run_mock_backend)
    api_thread.daemon = True
    api_thread.start()
    
    time.sleep(2) # Give it time to start
    
    # Start main app
    print("Starting FastAPI App on http://localhost:8080...")
    uvicorn.run(app, host="0.0.0.0", port=8080)
