import math
import threading
from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from typing import List, Literal, Optional
from datetime import date
from pydantic import BaseModel, ConfigDict, Field
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders
from mock_data import load_restock_orders, save_restock_orders

app = FastAPI(title="Factory Inventory Management System")

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    """Default 422 handler, made safe for NaN/Infinity inputs.

    FastAPI echoes the offending input in each error. A NaN or Infinity can't
    be JSON-encoded, so the default handler crashes with a 500; send those
    values back as strings instead.
    """
    def safe(value):
        if isinstance(value, float) and not math.isfinite(value):
            return str(value)
        if isinstance(value, dict):
            return {k: safe(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [safe(v) for v in value]
        return value
    return JSONResponse(status_code=422, content=jsonable_encoder({"detail": safe(exc.errors())}))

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
    # Strip before min_length runs, so whitespace-only text is rejected.
    model_config = ConfigDict(str_strip_whitespace=True)
    backlog_item_id: str
    supplier_name: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    unit_cost: float = Field(ge=0, allow_inf_nan=False)
    expected_delivery_date: date
    notes: Optional[str] = None

class Task(BaseModel):
    id: str
    title: str
    priority: Literal['low', 'medium', 'high']
    dueDate: str
    status: Literal['pending', 'completed']

class CreateTaskRequest(BaseModel):
    # Strip before min_length runs, so whitespace-only text is rejected.
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1)
    priority: Literal['low', 'medium', 'high'] = 'medium'
    dueDate: date

class RestockRecommendation(BaseModel):
    sku: str
    name: str
    quantity: int
    unit_cost: float
    line_total: float
    lead_time_days: int
    trend: str
    shortfall: int

class RestockRecommendationResponse(BaseModel):
    budget: float
    total_cost: float
    remaining: float
    max_useful_budget: float
    items: List[RestockRecommendation]

class RestockLine(BaseModel):
    sku: str
    quantity: int = Field(gt=0)

class CreateRestockOrderRequest(BaseModel):
    # Range checked in the route: a Pydantic error would echo nan/inf back in the
    # 422 body, which can't be JSON-encoded and turns into a 500.
    budget: float
    lines: List[RestockLine] = Field(min_length=1)

class RestockOrderLine(BaseModel):
    sku: str
    name: str
    quantity: int
    unit_cost: float
    line_total: float
    lead_time_days: int

class RestockOrder(BaseModel):
    id: str
    order_number: str
    created_date: str
    lines: List[RestockOrderLine]
    total_cost: float
    budget: float
    status: str
    lead_time_days: int
    expected_delivery: str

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
        # The Dashboard shows "View PO" vs "Create PO" based on this id, so it
        # must be present on reload, not only right after a PO is created.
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

def quarter_label(order_date: str) -> Optional[str]:
    """Return 'Q<n>-<year>' for an ISO order date, or None if it can't be parsed.

    Derived from the parsed year and month (not substring matching) so any
    year works and malformed dates are skipped instead of misfiled.
    """
    try:
        parsed = datetime.fromisoformat(order_date[:10])
    except (TypeError, ValueError):
        return None
    return f"Q{(parsed.month - 1) // 3 + 1}-{parsed.year}"

def filtered_report_orders(warehouse: Optional[str], category: Optional[str],
                           status: Optional[str], month: Optional[str]) -> list:
    """Orders for the report endpoints, using the same filters as /api/orders."""
    return filter_by_month(apply_filters(orders, warehouse, category, status), month)

@app.get("/api/reports/quarterly")
def get_quarterly_reports(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get quarterly performance reports with optional filtering"""
    quarters = {}

    for order in filtered_report_orders(warehouse, category, status, month):
        quarter = quarter_label(order.get('order_date', ''))
        if quarter is None:
            continue

        if quarter not in quarters:
            quarters[quarter] = {
                'quarter': quarter,
                'total_orders': 0,
                'total_revenue': 0,
                'delivered_orders': 0,
                'avg_order_value': 0,
                'fulfillment_rate': 0
            }

        quarters[quarter]['total_orders'] += 1
        quarters[quarter]['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            quarters[quarter]['delivered_orders'] += 1

    # Every bucket has at least one order, so the divisions are safe.
    result = []
    for data in quarters.values():
        data['avg_order_value'] = round(data['total_revenue'] / data['total_orders'], 2)
        data['fulfillment_rate'] = round((data['delivered_orders'] / data['total_orders']) * 100, 1)
        result.append(data)

    # Sort chronologically: by year, then quarter number ('Q1-2025' -> (2025, 1))
    result.sort(key=lambda x: (x['quarter'].split('-')[1], x['quarter'][1]))
    return result

@app.get("/api/reports/monthly-trends")
def get_monthly_trends(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get month-over-month trends with optional filtering"""
    months = {}

    for order in filtered_report_orders(warehouse, category, status, month):
        order_date = order.get('order_date', '')
        if not order_date:
            continue

        # Extract month (format: YYYY-MM-DD)
        month_key = order_date[:7]  # Gets YYYY-MM

        if month_key not in months:
            months[month_key] = {
                'month': month_key,
                'order_count': 0,
                'revenue': 0,
                'delivered_count': 0
            }

        months[month_key]['order_count'] += 1
        months[month_key]['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            months[month_key]['delivered_count'] += 1

    # Convert to list and sort
    result = list(months.values())
    result.sort(key=lambda x: x['month'])
    return result

# Restocking

# Items with a rising forecast are the most likely to run out, so they are
# funded first; within the same trend, the biggest shortfall goes first.
RESTOCK_ORDERS_LOCK = threading.Lock()

TREND_PRIORITY = {'increasing': 0, 'stable': 1, 'decreasing': 2}

def restock_candidates() -> list:
    """Forecast items that need restocking, in funding priority order."""
    # Units already on submitted restock orders will arrive, so they count
    # against the shortfall; otherwise the same gap would be recommended (and
    # paid for) again after every order.
    on_order = {}
    for order in load_restock_orders():
        if order.get('status') != 'Submitted':
            continue
        for line in order['lines']:
            on_order[line['sku']] = on_order.get(line['sku'], 0) + line['quantity']

    candidates = []
    for f in demand_forecasts:
        gap = f['forecasted_demand'] - f['current_demand']
        shortfall = max(gap - on_order.get(f['item_sku'], 0), 0)
        if shortfall > 0:
            candidates.append({**f, 'shortfall': shortfall})
    candidates.sort(key=lambda c: (TREND_PRIORITY.get(c['trend'], len(TREND_PRIORITY)), -c['shortfall']))
    return candidates

def compute_restock_recommendations(budget: float) -> dict:
    """Greedily fill the budget with restock lines in priority order."""
    candidates = restock_candidates()
    remaining = budget
    items = []
    for c in candidates:
        # Buy the whole shortfall if it fits; otherwise buy as many whole units
        # as the remaining budget allows, so the last funded item can be partial.
        quantity = min(c['shortfall'], math.floor(remaining / c['unit_cost']))
        if quantity <= 0:
            # Keep scanning: a cheaper item further down may still fit.
            continue
        line_total = round(quantity * c['unit_cost'], 2)
        remaining = round(remaining - line_total, 2)
        items.append({
            'sku': c['item_sku'],
            'name': c['item_name'],
            'quantity': quantity,
            'unit_cost': c['unit_cost'],
            'line_total': line_total,
            'lead_time_days': c['lead_time_days'],
            'trend': c['trend'],
            'shortfall': c['shortfall'],
        })
    total_cost = round(sum(i['line_total'] for i in items), 2)
    return {
        'budget': budget,
        'total_cost': total_cost,
        'remaining': round(budget - total_cost, 2),
        # Spending more than this buys nothing extra; the UI uses it as the slider max.
        'max_useful_budget': round(sum(c['shortfall'] * c['unit_cost'] for c in candidates), 2),
        'items': items,
    }

@app.get("/api/restocking/recommendations", response_model=RestockRecommendationResponse)
def get_restock_recommendations(budget: float = 0):
    """Recommend forecast items to restock within the given budget."""
    # FastAPI accepts "nan" and "inf" for float params; both slip past a < 0
    # check and then break math.floor() in the greedy fill, so reject them here.
    if not math.isfinite(budget) or budget < 0:
        raise HTTPException(status_code=400, detail="Budget must be a finite, non-negative number")
    return compute_restock_recommendations(budget)

@app.get("/api/restocking/orders", response_model=List[RestockOrder])
def get_restock_orders():
    """List submitted restocking orders, newest first."""
    return sorted(load_restock_orders(), key=lambda o: o['created_date'], reverse=True)

@app.post("/api/restocking/orders", response_model=RestockOrder, status_code=201)
def create_restock_order(request: CreateRestockOrderRequest):
    """Submit a restocking order and persist it."""
    if not math.isfinite(request.budget) or request.budget < 0:
        raise HTTPException(status_code=400, detail="Budget must be a finite, non-negative number")
    forecasts_by_sku = {f['item_sku']: f for f in demand_forecasts}
    lines = []
    for line in request.lines:
        forecast = forecasts_by_sku.get(line.sku)
        if not forecast:
            raise HTTPException(status_code=400, detail=f"Unknown SKU {line.sku}")
        # Prices and lead times come from server data, never from the client,
        # so a modified request can't change what the order costs.
        lines.append({
            'sku': line.sku,
            'name': forecast['item_name'],
            'quantity': line.quantity,
            'unit_cost': forecast['unit_cost'],
            'line_total': round(line.quantity * forecast['unit_cost'], 2),
            'lead_time_days': forecast['lead_time_days'],
        })

    total_cost = round(sum(l['line_total'] for l in lines), 2)
    if total_cost > request.budget:
        raise HTTPException(
            status_code=400,
            detail=f"Order total {total_cost} exceeds budget {request.budget}"
        )

    # Sync routes run in a threadpool: without the lock, two overlapping POSTs
    # would read the same file, get the same id and the second write would drop
    # the first order.
    with RESTOCK_ORDERS_LOCK:
        return _append_restock_order(request.budget, lines, total_cost)

def _append_restock_order(budget: float, lines: list, total_cost: float) -> dict:
    """Build and persist a restock order. Caller must hold RESTOCK_ORDERS_LOCK."""
    existing = load_restock_orders()
    # max+1 rather than len+1 keeps ids unique even if the file was edited by hand.
    next_id = max((int(o['id']) for o in existing if str(o.get('id', '')).isdigit()), default=0) + 1
    now = datetime.now().replace(microsecond=0)
    # The order arrives complete only when its slowest item does.
    lead_time_days = max(l['lead_time_days'] for l in lines)
    order = {
        'id': str(next_id),
        'order_number': f"RST-{now.year}-{next_id:04d}",
        'created_date': now.isoformat(),
        'lines': lines,
        'total_cost': total_cost,
        'budget': budget,
        'status': 'Submitted',
        'lead_time_days': lead_time_days,
        'expected_delivery': (now + timedelta(days=lead_time_days)).isoformat(),
    }
    save_restock_orders(existing + [order])
    return order

# Purchase orders (in memory, like the other mock data: lost on restart)

@app.post("/api/purchase-orders", response_model=PurchaseOrder, status_code=201)
def create_purchase_order(request: CreatePurchaseOrderRequest):
    """Create a purchase order for a backlog item."""
    if not any(b["id"] == request.backlog_item_id for b in backlog_items):
        raise HTTPException(status_code=404, detail=f"Backlog item {request.backlog_item_id} not found")
    # The UI models one PO per backlog item (Create PO turns into View PO).
    if any(po["backlog_item_id"] == request.backlog_item_id for po in purchase_orders):
        raise HTTPException(status_code=409, detail=f"Backlog item {request.backlog_item_id} already has a purchase order")

    next_id = max((int(po["id"]) for po in purchase_orders if str(po.get("id", "")).isdigit()), default=0) + 1
    po = {
        "id": str(next_id),
        "backlog_item_id": request.backlog_item_id,
        "supplier_name": request.supplier_name.strip(),
        "quantity": request.quantity,
        "unit_cost": request.unit_cost,
        "expected_delivery_date": request.expected_delivery_date.isoformat(),
        "status": "Pending",
        "created_date": datetime.now().replace(microsecond=0).isoformat(),
        "notes": request.notes,
    }
    purchase_orders.append(po)
    return po

@app.get("/api/purchase-orders/{backlog_item_id}", response_model=PurchaseOrder)
def get_purchase_order_by_backlog_item(backlog_item_id: str):
    """Get the purchase order for a backlog item."""
    po = next((po for po in purchase_orders if po["backlog_item_id"] == backlog_item_id), None)
    if not po:
        raise HTTPException(status_code=404, detail=f"No purchase order found for backlog item {backlog_item_id}")
    return po

# Tasks (in memory: lost on restart)

tasks: list = []

# The client merges these with hard-coded mock tasks that use numeric ids 1..n,
# so API ids get a prefix to never collide with them.
def _next_task_id() -> str:
    numbers = [int(t["id"].split("-", 1)[1]) for t in tasks if t["id"].split("-", 1)[1].isdigit()]
    return f"task-{max(numbers, default=0) + 1}"

def _find_task(task_id: str) -> dict:
    task = next((t for t in tasks if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return task

@app.get("/api/tasks", response_model=List[Task])
def get_tasks():
    """List tasks, newest first."""
    return list(reversed(tasks))

@app.post("/api/tasks", response_model=Task, status_code=201)
def create_task(request: CreateTaskRequest):
    """Create a pending task."""
    task = {
        "id": _next_task_id(),
        "title": request.title.strip(),
        "priority": request.priority,
        "dueDate": request.dueDate.isoformat(),
        "status": "pending",
    }
    tasks.append(task)
    return task

@app.patch("/api/tasks/{task_id}", response_model=Task)
def toggle_task(task_id: str):
    """Toggle a task between pending and completed."""
    task = _find_task(task_id)
    task["status"] = "completed" if task["status"] == "pending" else "pending"
    return task

@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: str):
    """Delete a task."""
    task = _find_task(task_id)
    tasks.remove(task)
    return {"deleted": task_id}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
