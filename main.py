import os
import threading
import time
from dotenv import load_dotenv
from agent_orchestrator import app as agent_app
from voice_ux import VoiceUX
from langchain_core.messages import HumanMessage

load_dotenv()

# Config
PORCUPINE_API_KEY = os.getenv("PVPORCUPINE_API_KEY")

def agent_callback(query_text: str):
    inputs = {"messages": [HumanMessage(content=query_text)]}
    # Run the graph
    result = agent_app.invoke(inputs)
    return result.get("final_response", "Maaf kijiye, main samajh nahi paya.")

def run_backend():
    # Start the mock ARMS API in a separate thread
    import uvicorn
    from mock_arms_api import app as api_app
    uvicorn.run(api_app, host="0.0.0.0", port=8000)

if __name__ == "__main__":
    # Start the mock ARMS API
    api_thread = threading.Thread(target=run_backend)
    api_thread.daemon = True
    api_thread.start()
    
    time.sleep(2) # Give it time to start
    
    # Start the voice loop
    if not PORCUPINE_API_KEY:
        print("PORCUPINE_API_KEY not found in .env. Falling back to text mode.")
        while True:
            query = input("You (text): ")
            response = agent_callback(query)
            print(f"Copilot: {response}")
    else:
        ux = VoiceUX(porcupine_api_key=PORCUPINE_API_KEY)
        ux.run_loop(agent_callback)
