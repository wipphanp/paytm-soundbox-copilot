from fastapi import FastAPI, Query
from pydantic import BaseModel
from typing import List, Dict, Any
from datetime import date

app = FastAPI(title="Mock ARMS API")

# Mock data for a Kirana Store
MERCHANT_ID = "12345"

MOCK_SALES = {
    "today": {
        "total_revenue": 8540,
        "orders_count": 42,
        "payment_modes": {"UPI": 5200, "Cash": 2800, "Card": 540},
        "top_selling_items": [
            {"item": "Milk (Amul Taaza 1L)", "qty": 25, "revenue": 1650},
            {"item": "Bread (Harvest Gold)", "qty": 15, "revenue": 750},
            {"item": "Sugar (1kg)", "qty": 10, "revenue": 450}
        ],
        "growth_vs_yesterday": "+8%"
    },
    "this_week": {
        "total_revenue": 58200,
        "growth_yoy": "+12%"
    }
}

MOCK_INVENTORY = {
    "items": [
        {"item": "Milk (Amul Taaza 1L)", "stock": 12, "unit": "packets", "threshold": 20, "supplier": "Amul Dairy", "price": 66},
        {"item": "Bread (Harvest Gold)", "stock": 5, "unit": "packets", "threshold": 10, "supplier": "Harvest Distributors", "price": 50},
        {"item": "Sugar (1kg)", "stock": 45, "unit": "kg", "threshold": 30, "supplier": "Local Wholesaler", "price": 45},
        {"item": "Atta (Aashirvaad 5kg)", "stock": 8, "unit": "bags", "threshold": 15, "supplier": "ITC Ltd", "price": 280},
        {"item": "Cooking Oil (Fortune 1L)", "stock": 22, "unit": "bottles", "threshold": 10, "supplier": "Adani Wilmar", "price": 145},
        {"item": "Maggi (70g)", "stock": 150, "unit": "packets", "threshold": 50, "supplier": "Nestle", "price": 14},
        {"item": "Tea (Tata Tea Gold 250g)", "stock": 4, "unit": "packs", "threshold": 12, "supplier": "Tata Consumer", "price": 160},
        {"item": "Besan (500g)", "stock": 15, "unit": "packets", "threshold": 10, "supplier": "Fortune", "price": 60},
        {"item": "Moong Dal (1kg)", "stock": 3, "unit": "kg", "threshold": 10, "supplier": "Local Vendor", "price": 120},
        {"item": "Coca Cola (250ml)", "stock": 48, "unit": "bottles", "threshold": 24, "supplier": "Coke Bottlers", "price": 20},
        {"item": "Kurkure (Masala Munch)", "stock": 10, "unit": "packets", "threshold": 30, "supplier": "PepsiCo", "price": 20}
    ],
    "low_stock_count": 6
}

MOCK_CREDIT = {
    "summary": {
        "total_outstanding": 18750,
        "active_customers": 22,
        "high_risk_customers": 5
    },
    "customers": [
        {"name": "Ravi Sharma", "due": 1200, "limit": 3000, "last_payment": "2026-03-10", "status": "Active"},
        {"name": "Sita Devi", "due": 450, "limit": 1500, "last_payment": "2026-03-15", "status": "Active"},
        {"name": "Amit Kumar", "due": 2800, "limit": 3000, "last_payment": "2026-02-20", "status": "Overdue"},
        {"name": "Priya Singh", "due": 0, "limit": 2000, "last_payment": "2026-03-17", "status": "Active"},
        {"name": "Vikram Singh", "due": 3500, "limit": 3000, "last_payment": "2026-01-15", "status": "Blocked"},
        {"name": "Rahul Verma", "due": 150, "limit": 1000, "last_payment": "2026-03-18", "status": "Active"},
        {"name": "Mohan Lal", "due": 4200, "limit": 4000, "last_payment": "2026-02-05", "status": "Blocked"}
    ]
}

MOCK_SETTLEMENTS = {
    "today_settled": 7800,
    "pending_settlement": 740,
    "next_settlement_time": "Tomorrow, 7:00 AM",
    "bank_name": "State Bank of India (****4321)"
}

@app.get("/arms/sales")
async def get_sales_summary(date: str = Query("today"), merchant: str = Query(...)):
    if merchant == MERCHANT_ID:
        if date == "today":
            return MOCK_SALES["today"]
        return MOCK_SALES["this_week"]
    return {"error": "Merchant not found"}

@app.get("/arms/inventory")
async def check_inventory(merchant: str = Query(...), filter: str = Query(None)):
    if merchant == MERCHANT_ID:
        if filter == "low_stock":
            low_stock_items = [i for i in MOCK_INVENTORY["items"] if i["stock"] <= i["threshold"]]
            return {"items": low_stock_items, "count": len(low_stock_items)}
        return MOCK_INVENTORY
    return {"error": "Merchant not found"}

class NewItemRequest(BaseModel):
    item: str
    supplier: str
    stock: int = 0
    threshold: int = 10
    price: float = 0
    unit: str = "packets"

@app.post("/arms/inventory")
async def add_inventory_item(request: NewItemRequest, merchant: str = Query(...)):
    if merchant == MERCHANT_ID:
        # Check if item already exists
        existing = next((i for i in MOCK_INVENTORY["items"] if i["item"].lower() == request.item.lower()), None)
        if existing:
            return {"message": f"{request.item} already exists in inventory", "status": "exists"}
        
        new_item = {
            "item": request.item,
            "stock": request.stock,
            "unit": request.unit,
            "threshold": request.threshold,
            "supplier": request.supplier,
            "price": request.price
        }
        MOCK_INVENTORY["items"].append(new_item)
        return {"message": f"{request.item} added successfully with supplier {request.supplier}", "status": "success", "item": new_item}
    return {"error": "Merchant not found"}

@app.get("/arms/credit")
async def get_credit_details(merchant: str = Query(...), customer: str = Query(None)):
    if merchant == MERCHANT_ID:
        if customer:
            cust_data = next((c for c in MOCK_CREDIT["customers"] if customer.lower() in c["name"].lower()), None)
            if cust_data:
                return cust_data
            return {"error": "Customer not found"}
        return MOCK_CREDIT
    return {"error": "Merchant not found"}

@app.get("/paytm/settlements")
async def get_settlements(date: str = Query(...)):
    return MOCK_SETTLEMENTS

class ReorderRequest(BaseModel):
    item: str
    qty: int

@app.post("/actions/reorder")
async def reorder_item(request: ReorderRequest):
    return {"message": f"Order placed for {request.qty} units of {request.item}", "status": "success", "eta": "tomorrow"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
