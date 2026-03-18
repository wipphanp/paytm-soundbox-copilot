import os
import requests
from typing import Annotated, TypedDict, List, Dict, Any, Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END
from dotenv import load_dotenv

load_dotenv()

# Configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
BACKEND_URL = os.getenv("FASTAPI_BACKEND_URL", "http://localhost:8000")
MERCHANT_ID = "12345"

# Define the state
class AgentState(TypedDict):
    messages: List[BaseMessage]
    intent: Optional[str]
    slots: Dict[str, Any]
    tool_results: Dict[str, Any]
    final_response: Optional[str]

# Define tools
def get_sales_summary(date_str: str = "today"):
    response = requests.get(f"{BACKEND_URL}/arms/sales", params={"date": date_str, "merchant": MERCHANT_ID})
    return response.json()

def check_inventory(filter_type: Optional[str] = None):
    params = {"merchant": MERCHANT_ID}
    if filter_type:
        params["filter"] = filter_type
    response = requests.get(f"{BACKEND_URL}/arms/inventory", params=params)
    return response.json()

def get_credit_details(customer_name: Optional[str] = None):
    params = {"merchant": MERCHANT_ID}
    if customer_name:
        params["customer"] = customer_name
    response = requests.get(f"{BACKEND_URL}/arms/credit", params=params)
    return response.json()

def get_settlements():
    response = requests.get(f"{BACKEND_URL}/paytm/settlements", params={"date": "today"})
    return response.json()

def place_reorder(item: str, qty: int):
    response = requests.post(f"{BACKEND_URL}/actions/reorder", json={"item": item, "qty": qty})
    return response.json()

def add_inventory_item(item: str, supplier: str, stock: int = 0, threshold: int = 10, price: float = 0, unit: str = "packets"):
    payload = {
        "item": item,
        "supplier": supplier,
        "stock": stock,
        "threshold": threshold,
        "price": price,
        "unit": unit
    }
    response = requests.post(f"{BACKEND_URL}/arms/inventory", params={"merchant": MERCHANT_ID}, json=payload)
    return response.json()

# LLM setup (using ChatOpenAI as a wrapper for Groq)
llm = ChatOpenAI(
    api_key=GROQ_API_KEY,
    base_url="https://api.groq.com/openai/v1",
    model="llama-3.3-70b-versatile"
)

# Nodes
def intent_detection(state: AgentState):
    user_query = state["messages"][-1].content
    prompt = f"""
    Analyze the user query and detect the intent and slots for a Kirana shop owner.
    The shopkeeper might speak in informal Hinglish, use colloquialisms, or ask briefly.
    
    INTENT GUIDELINES:
    - GET_SALES: Queries about money earned, galla, kamai, sales, revenue, payment modes.
      (e.g., "aaj kitna galla hua?", "total sales kitni hai?", "UPI se kitna aaya?")
    - CHECK_INVENTORY: Queries about stock, maal, items, availability, low stock.
      (e.g., "maal kitna bacha hai?", "sugar ka stock check karo", "kya khatam ho raha hai?")
    - GET_CREDIT: Queries about udhaari, credit, dues, customer balances.
      (e.g., "Ravi ka kitna udhaari hai?", "udhaari ki list dikhao", "kis kis ka paisa baaki hai?")
    - GET_SETTLEMENTS: Queries about bank transfers, settlement, paytm payments to bank.
      (e.g., "paisa bank mein kab aayega?", "aaj ka settlement hua?", "pending settlement kitna hai?")
    - REORDER_ITEM: Requests to buy/order more stock.
      (e.g., "10 kilo chini mangwa lo", "milk reorder karo")
    - ADD_ITEM: Adding a new item to the inventory list with supplier details.
      (e.g., "Surf Excel ko list mein add karo, supplier XYZ hai", "Naya item add karo: Soap, supplier ABC")
    
    Query: {user_query}
    
    Respond in JSON format only:
    {{
        "intent": "INTENT_NAME",
        "slots": {{ "item": "item_name", "qty": 0, "customer": "customer_name", "filter": "low_stock", "supplier": "supplier_name", "price": 0 }}
    }}
    """
    response = llm.invoke([SystemMessage(content="You are an expert Kirana shop assistant who understands informal Hinglish perfectly."), HumanMessage(content=prompt)])
    import json
    try:
        content = response.content.replace("```json", "").replace("```", "").strip()
        data = json.loads(content)
        print(f"Detected intent: {data['intent']}, slots: {data.get('slots', {})}")
        return {"intent": data["intent"], "slots": data.get("slots", {})}
    except Exception as e:
        print(f"Error in intent detection: {e}. Content: {response.content}")
        return {"intent": "UNKNOWN", "slots": {}}

def tool_execution(state: AgentState):
    intent = state["intent"]
    slots = state["slots"]
    results = {}
    print(f"Executing tools for intent: {intent}")
    
    if intent == "GET_SALES":
        results["sales"] = get_sales_summary()
    elif intent == "CHECK_INVENTORY":
        # Check if they asked for a specific item in inventory
        item_query = slots.get("item")
        inventory = check_inventory(filter_type=slots.get("filter"))
        if item_query and "items" in inventory:
            # Try to find specific item
            specific_item = next((i for i in inventory["items"] if item_query.lower() in i["item"].lower()), None)
            if specific_item:
                results["inventory"] = {"items": [specific_item], "count": 1}
            else:
                # ITEM NOT FOUND LOGIC
                results["inventory"] = {"items": [], "count": 0, "missing_item": item_query}
        else:
            results["inventory"] = inventory
    elif intent == "GET_CREDIT":
        results["credit"] = get_credit_details(customer_name=slots.get("customer"))
    elif intent == "GET_SETTLEMENTS":
        results["settlements"] = get_settlements()
    elif intent == "REORDER_ITEM":
        results["reorder"] = place_reorder(slots.get("item", "milk"), slots.get("qty", 50))
        results["inventory"] = check_inventory()
    elif intent == "ADD_ITEM":
        results["add_item"] = add_inventory_item(
            item=slots.get("item"),
            supplier=slots.get("supplier"),
            price=slots.get("price", 0)
        )
    
    print(f"Tool results: {results}")
    return {"tool_results": results}

def response_generation(state: AgentState):
    results = state["tool_results"]
    user_query = state["messages"][-1].content
    intent = state["intent"]
    
    if intent == "UNKNOWN":
        return {"final_response": "Maaf kijiye, main aapka sawal samajh nahi paya. Kya aap sales, stock, ya udhaari ke baare mein puchna chahte hain?"}

    prompt = f"""
    You are Paytm Merchant Copilot for a Kirana Store. 
    Use the following data to answer the shopkeeper's query.
    
    CONVENTIONS:
    - Udhaari = Credit/Due
    - Maal/Stock = Inventory
    - Kamai/Galla = Sales/Revenue
    
    MISSING ITEM LOGIC:
    - If the tool data shows "missing_item", it means the item is NOT in the inventory list.
    - Inform the shopkeeper: "Bhaiya, [item] hamari list mein nahi hai."
    - THEN ASK: "Kya aap ise list mein add karna chahenge? Agar haan, toh supplier ka naam bata dijiye taaki main ise save kar sakun."
    
    ADD ITEM SUCCESS:
    - If "add_item" tool result is successful, confirm to the shopkeeper that the item and supplier have been added to the records.
    
    Speak in simple, friendly Hindi (using English words where common, i.e., Hinglish). 
    Be brief, helpful, and respectful. Give direct answers.
    
    IMPORTANT: Base your answer ONLY on the provided tool data.
    If data is missing for a specific item/customer, say you don't have that record.
    
    Tool Data: {results}
    User Query: {user_query}
    """
    response = llm.invoke([SystemMessage(content="You are a helpful merchant assistant."), HumanMessage(content=prompt)])
    return {"final_response": response.content}

# Graph
workflow = StateGraph(AgentState)

workflow.add_node("detect_intent", intent_detection)
workflow.add_node("execute_tools", tool_execution)
workflow.add_node("generate_response", response_generation)

workflow.set_entry_point("detect_intent")
workflow.add_edge("detect_intent", "execute_tools")
workflow.add_edge("execute_tools", "generate_response")
workflow.add_edge("generate_response", END)

app = workflow.compile()

if __name__ == "__main__":
    # Test
    inputs = {"messages": [HumanMessage(content="Aaj ka sale kitna hai?")]}
    for output in app.stream(inputs):
        print(output)
