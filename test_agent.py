import os
from dotenv import load_dotenv
from agent_orchestrator import app as agent_app
from langchain_core.messages import HumanMessage
import threading
import time
import uvicorn
from mock_arms_api import app as api_app

load_dotenv()

def run_backend():
    uvicorn.run(api_app, host="0.0.0.0", port=8000)

if __name__ == "__main__":
    # Start the mock ARMS API
    api_thread = threading.Thread(target=run_backend)
    api_thread.daemon = True
    api_thread.start()
    
    time.sleep(2) # Give it time to start
    
    print("Backend started. Testing agent...")
    
    # Test queries
    queries = [
        "Aaj ka sale kitna hai?",
        "Doodh reorder karo",
        "Top credit customers kaun hai?"
    ]
    
    for query in queries:
        print(f"\nUser: {query}")
        inputs = {"messages": [HumanMessage(content=query)]}
        result = agent_app.invoke(inputs)
        print(f"Copilot: {result.get('final_response')}")
