from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import math
from datetime import date
from typing import List, Optional
from pydantic import BaseModel
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders

app = FastAPI(title="Factory Inventory Management System")

# Quarter mapping for date filtering
QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    """Filter items by month/quarter based on order_date field"""
    if not month or month == 'all':
        return items

    if month.startswith('Q'):
        # Handle quarters
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        # Direct month match
        return [item for item in items if month in item.get('order_date', '')]

    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    """Apply common filters to a list of items"""
    filtered = items

    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]

    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]

    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]

    return filtered

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data models
class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str
    # Invented values used by the Restocking tab (see docs/restocking-assumptions.md)
    unit_cost: float
    lead_time_days: int

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    has_purchase_order: Optional[bool] = False
    # The dashboard decides "Create PO" vs "View PO" from this id
    purchase_order_id: Optional[str] = None

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

class CreatePurchaseOrderRequest(BaseModel):
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: date  # ISO 8601 (YYYY-MM-DD), validated by Pydantic
    notes: Optional[str] = None

# API endpoints
@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get all inventory items with optional filtering"""
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """Get a specific inventory item"""
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all orders with optional filtering"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)
    return filtered_orders

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order"""
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    """Get demand forecasts"""
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog():
    """Get backlog items with purchase order status"""
    # Add has_purchase_order flag to each backlog item
    result = []
    for item in backlog_items:
        item_dict = dict(item)
        # Check if this backlog item has a purchase order
        po = next((po for po in purchase_orders if po["backlog_item_id"] == item["id"]), None)
        item_dict["has_purchase_order"] = po is not None
        item_dict["purchase_order_id"] = po["id"] if po else None
        result.append(item_dict)
    return result

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get summary statistics for dashboard with optional filtering"""
    # Filter inventory
    filtered_inventory = apply_filters(inventory_items, warehouse, category)

    # Filter orders
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    total_inventory_value = sum(item["quantity_on_hand"] * item["unit_cost"] for item in filtered_inventory)
    low_stock_items = len([item for item in filtered_inventory if item["quantity_on_hand"] <= item["reorder_point"]])
    pending_orders = len([order for order in filtered_orders if order["status"] in ["Processing", "Backordered"]])
    # Backlog items carry no warehouse/category of their own, so they follow the
    # inventory filters through their SKU (same rule the dashboard table uses)
    if (warehouse and warehouse != 'all') or (category and category != 'all'):
        filtered_skus = {item["sku"] for item in filtered_inventory}
        total_backlog_items = len([b for b in backlog_items if b["item_sku"] in filtered_skus])
    else:
        total_backlog_items = len(backlog_items)

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "low_stock_items": low_stock_items,
        "pending_orders": pending_orders,
        "total_backlog_items": total_backlog_items,
        "total_orders_value": sum(order["total_value"] for order in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    """Get spending summary statistics"""
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    """Get monthly spending breakdown"""
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    """Get spending by category"""
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    """Get recent transactions"""
    return recent_transactions

@app.get("/api/reports/quarterly")
def get_quarterly_reports():
    """Get quarterly performance reports"""
    # Calculate quarterly statistics from orders
    quarters = {}

    for order in orders:
        order_date = order.get('order_date', '')
        # Determine quarter
        if '2025-01' in order_date or '2025-02' in order_date or '2025-03' in order_date:
            quarter = 'Q1-2025'
        elif '2025-04' in order_date or '2025-05' in order_date or '2025-06' in order_date:
            quarter = 'Q2-2025'
        elif '2025-07' in order_date or '2025-08' in order_date or '2025-09' in order_date:
            quarter = 'Q3-2025'
        elif '2025-10' in order_date or '2025-11' in order_date or '2025-12' in order_date:
            quarter = 'Q4-2025'
        else:
            continue

        if quarter not in quarters:
            quarters[quarter] = {
                'quarter': quarter,
                'total_orders': 0,
                'total_revenue': 0,
                'delivered_orders': 0,
                'avg_order_value': 0
            }

        quarters[quarter]['total_orders'] += 1
        quarters[quarter]['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            quarters[quarter]['delivered_orders'] += 1

    # Calculate averages and fulfillment rate
    result = []
    for q, data in quarters.items():
        if data['total_orders'] > 0:
            data['avg_order_value'] = round(data['total_revenue'] / data['total_orders'], 2)
            data['fulfillment_rate'] = round((data['delivered_orders'] / data['total_orders']) * 100, 1)
        result.append(data)

    # Sort by quarter
    result.sort(key=lambda x: x['quarter'])
    return result

@app.get("/api/reports/monthly-trends")
def get_monthly_trends():
    """Get month-over-month trends"""
    months = {}

    for order in orders:
        order_date = order.get('order_date', '')
        if not order_date:
            continue

        # Extract month (format: YYYY-MM-DD)
        month = order_date[:7]  # Gets YYYY-MM

        if month not in months:
            months[month] = {
                'month': month,
                'order_count': 0,
                'revenue': 0,
                'delivered_count': 0
            }

        months[month]['order_count'] += 1
        months[month]['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            months[month]['delivered_count'] += 1

    # Convert to list and sort
    result = list(months.values())
    result.sort(key=lambda x: x['month'])
    return result

# ---------------------------------------------------------------------------
# Restocking: budget-based recommendations from the demand forecast
# ---------------------------------------------------------------------------

# Submitted restocking orders live in memory, like the rest of the mock data,
# so they are lost when the server restarts.
restock_orders: List[dict] = []

# Slider granularity, in dollars
RESTOCK_BUDGET_STEP = 500

class RestockItem(BaseModel):
    item_sku: str
    item_name: str
    quantity: int
    unit_cost: float
    line_total: float
    lead_time_days: int
    trend: str
    growth_pct: float

class RestockRecommendation(BaseModel):
    budget: float
    budget_min: float
    budget_max: float
    budget_step: float
    recommended: List[RestockItem]
    skipped: List[RestockItem]
    total_cost: float
    remaining_budget: float

class CreateRestockOrderRequest(BaseModel):
    budget: float
    item_skus: List[str]

class RestockOrder(BaseModel):
    id: str
    order_number: str
    items: List[RestockItem]
    total_value: float
    budget: float
    status: str
    submitted_date: str
    lead_time_days: int
    expected_delivery: str

def _restock_line(forecast: dict) -> dict:
    """Turn a demand forecast into a restock line that covers the forecasted demand."""
    quantity = forecast["forecasted_demand"]
    current = forecast["current_demand"]
    growth = (forecast["forecasted_demand"] - current) / current * 100 if current else 0.0
    return {
        "item_sku": forecast["item_sku"],
        "item_name": forecast["item_name"],
        "quantity": quantity,
        "unit_cost": forecast["unit_cost"],
        "line_total": round(quantity * forecast["unit_cost"], 2),
        "lead_time_days": forecast["lead_time_days"],
        "trend": forecast["trend"],
        "growth_pct": round(growth, 1),
    }

# Lower number = restock first
TREND_PRIORITY = {"increasing": 0, "stable": 1, "decreasing": 2}

def _ranked_restock_lines() -> List[dict]:
    """All forecast items, most urgent first: rising demand before stable before
    falling, then by demand growth within the same trend."""
    lines = [_restock_line(f) for f in demand_forecasts]
    lines.sort(key=lambda l: (TREND_PRIORITY.get(l["trend"], 3), -l["growth_pct"]))
    return lines

def _check_budget(budget: float) -> None:
    # NaN slips through "< 0" (every comparison with NaN is False) and then breaks
    # JSON serialisation of the response, so reject non-finite values explicitly
    if not math.isfinite(budget) or budget < 0:
        raise HTTPException(status_code=400, detail="Budget must be a finite number, zero or positive")

def _restock_budget_max() -> float:
    """Cost of restocking every item fully, rounded up to the slider step."""
    full_cost = sum(l["line_total"] for l in _ranked_restock_lines())
    return float(-(-full_cost // RESTOCK_BUDGET_STEP) * RESTOCK_BUDGET_STEP)

@app.get("/api/restocking/recommendations", response_model=RestockRecommendation)
def get_restock_recommendations(budget: Optional[float] = None):
    """Recommend which forecast items to restock within a budget.

    Items are all-or-nothing (no partial quantities). We walk the ranked list and
    take every item that still fits; an item that doesn't fit is skipped but we keep
    going, because a cheaper, lower-priority item may still fit in what's left.
    """
    budget_max = _restock_budget_max()
    if budget is None:
        # Default the slider to half of the full restock cost, on a step boundary
        budget = (budget_max / 2) // RESTOCK_BUDGET_STEP * RESTOCK_BUDGET_STEP
    _check_budget(budget)

    recommended, skipped, total = [], [], 0.0
    for line in _ranked_restock_lines():
        # Round the running total: float drift (36500.000000000004) must not push out
        # an item that fits the budget exactly
        if round(total + line["line_total"], 2) <= budget:
            recommended.append(line)
            total = round(total + line["line_total"], 2)
        else:
            skipped.append(line)

    return {
        "budget": budget,
        "budget_min": 0,
        "budget_max": budget_max,
        "budget_step": RESTOCK_BUDGET_STEP,
        "recommended": recommended,
        "skipped": skipped,
        "total_cost": round(total, 2),
        "remaining_budget": round(budget - total, 2),
    }

@app.get("/api/restock-orders", response_model=List[RestockOrder])
def get_restock_orders():
    """Submitted restocking orders, newest first"""
    return list(reversed(restock_orders))

@app.post("/api/restock-orders", response_model=RestockOrder, status_code=201)
def create_restock_order(request: CreateRestockOrderRequest):
    """Submit a restocking order.

    The client only sends SKUs: prices and quantities are recomputed here so they
    can't be tampered with, and the total is re-checked against the budget. Any
    subset of forecast items is accepted (not only the exact recommendation), so a
    future "untick an item" UI needs no backend change.
    """
    from datetime import datetime, timedelta

    _check_budget(request.budget)
    if not request.item_skus:
        raise HTTPException(status_code=400, detail="Select at least one item")
    if len(set(request.item_skus)) != len(request.item_skus):
        raise HTTPException(status_code=400, detail="Duplicate items in order")

    lines_by_sku = {l["item_sku"]: l for l in _ranked_restock_lines()}
    unknown = [sku for sku in request.item_skus if sku not in lines_by_sku]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown SKUs: {', '.join(unknown)}")

    items = [lines_by_sku[sku] for sku in request.item_skus]
    total = round(sum(i["line_total"] for i in items), 2)
    if total > request.budget:
        raise HTTPException(status_code=400, detail="Order total exceeds budget")

    # Everything ships together, so the order arrives when its slowest item does
    lead_time = max(i["lead_time_days"] for i in items)
    submitted = datetime.now().replace(microsecond=0)
    number = len(restock_orders) + 1
    order = {
        "id": f"rst-{number}",
        "order_number": f"RST-{number:04d}",
        "items": items,
        "total_value": total,
        "budget": request.budget,
        "status": "Submitted",
        "submitted_date": submitted.isoformat(),
        "lead_time_days": lead_time,
        "expected_delivery": (submitted + timedelta(days=lead_time)).isoformat(),
    }
    restock_orders.append(order)
    return order

# ---------------------------------------------------------------------------
# Purchase orders for backlog items (dashboard "Create PO" / "View PO")
# ---------------------------------------------------------------------------

@app.post("/api/purchase-orders", response_model=PurchaseOrder, status_code=201)
def create_purchase_order(request: CreatePurchaseOrderRequest):
    """Create a PO for a backlog item; one PO per backlog item (stored in memory)"""
    from datetime import datetime

    if not any(b["id"] == request.backlog_item_id for b in backlog_items):
        raise HTTPException(status_code=404, detail="Backlog item not found")
    if any(po["backlog_item_id"] == request.backlog_item_id for po in purchase_orders):
        raise HTTPException(status_code=409, detail="This backlog item already has a purchase order")
    if request.quantity <= 0 or not math.isfinite(request.unit_cost) or request.unit_cost <= 0:
        raise HTTPException(status_code=400, detail="Quantity and unit cost must be positive")
    if not request.supplier_name.strip():
        raise HTTPException(status_code=400, detail="Supplier name is required")

    po = {
        "id": f"PO-{len(purchase_orders) + 1:04d}",
        **request.model_dump(mode="json"),  # dates back to ISO strings for storage
        "supplier_name": request.supplier_name.strip(),
        "status": "Pending",
        "created_date": datetime.now().replace(microsecond=0).isoformat(),
    }
    purchase_orders.append(po)
    return po

@app.get("/api/purchase-orders/{backlog_item_id}", response_model=PurchaseOrder)
def get_purchase_order_by_backlog_item(backlog_item_id: str):
    """Get the PO attached to a backlog item (the frontend looks POs up by backlog item)"""
    po = next((po for po in purchase_orders if po["backlog_item_id"] == backlog_item_id), None)
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return po

# ---------------------------------------------------------------------------
# Tasks (profile menu "My Tasks"). The frontend merges these with the mock
# tasks of the current user; ids are strings ("task-N") so they never collide
# with the numeric ids of the mock tasks.
# ---------------------------------------------------------------------------

class Task(BaseModel):
    id: str
    title: str
    priority: str
    dueDate: str
    status: str

class CreateTaskRequest(BaseModel):
    title: str
    priority: str = "medium"
    dueDate: date  # ISO 8601 (YYYY-MM-DD)

class DeleteTaskResponse(BaseModel):
    deleted: str

tasks: List[dict] = []
_task_counter = 0

@app.get("/api/tasks", response_model=List[Task])
def get_tasks():
    return tasks

@app.post("/api/tasks", response_model=Task, status_code=201)
def create_task(request: CreateTaskRequest):
    global _task_counter
    if not request.title.strip():
        raise HTTPException(status_code=400, detail="Title is required")
    if request.priority not in ("high", "medium", "low"):
        raise HTTPException(status_code=400, detail="Priority must be high, medium or low")
    # Counter instead of len(tasks): ids must stay unique after deletions
    _task_counter += 1
    task = {"id": f"task-{_task_counter}", "title": request.title.strip(),
            "priority": request.priority, "dueDate": request.dueDate.isoformat(), "status": "pending"}
    # Newest first, matching the frontend's unshift()
    tasks.insert(0, task)
    return task

@app.delete("/api/tasks/{task_id}", response_model=DeleteTaskResponse)
def delete_task(task_id: str):
    task = next((t for t in tasks if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    tasks.remove(task)
    return {"deleted": task_id}

@app.patch("/api/tasks/{task_id}", response_model=Task)
def toggle_task(task_id: str):
    """Toggle a task between pending and completed (the frontend sends no body)"""
    task = next((t for t in tasks if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    task["status"] = "completed" if task["status"] == "pending" else "pending"
    return task

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
