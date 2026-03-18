from agent_orchestrator import app as agent_app
from langchain_core.messages import HumanMessage
import os
from dotenv import load_dotenv

load_dotenv()

def run_test():
    query = "50 litre doodh order kar do" # Reorder 50L milk
    inputs = {"messages": [HumanMessage(content=query)]}
    result = agent_app.invoke(inputs)
    print(f"AGENT_RESPONSE: {result.get('final_response')}")

if __name__ == "__main__":
    run_test()
