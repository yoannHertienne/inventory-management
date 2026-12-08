"""
Mock data for the Factory Inventory Management System
This module loads sample data from JSON files for inventory items, orders, demand forecasts, and backlog items.
All data is from September 2025 and includes warehouse, category, and date fields for filtering.
"""

import json
import os

# Get the directory where this file is located
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')

def load_json_file(filename):
    """Load data from a JSON file in the data directory"""
    filepath = os.path.join(DATA_DIR, filename)
    with open(filepath, 'r') as f:
        return json.load(f)

# Load all datasets from JSON files
inventory_items = load_json_file('inventory.json')
orders = load_json_file('orders.json')
demand_forecasts = load_json_file('demand_forecasts.json')
backlog_items = load_json_file('backlog_items.json')

# Load spending data
spending_data = load_json_file('spending.json')
spending_summary = spending_data['spending_summary']
monthly_spending = spending_data['monthly_spending']
category_spending = spending_data['category_spending']

# Load transactions
recent_transactions = load_json_file('transactions.json')

# Load purchase orders
purchase_orders = load_json_file('purchase_orders.json')

# All data is now loaded from JSON files in the data/ directory
# This allows for easier maintenance and updates of the sample data

# Restocking orders are the only data the app writes back to disk, so they
# survive a server restart. The path is a module-level constant so tests can
# monkeypatch it to a temporary file instead of touching the real data file.
RESTOCK_ORDERS_FILE = os.path.join(DATA_DIR, 'restock_orders.json')

def load_restock_orders():
    """Load submitted restocking orders; a missing file means none yet."""
    if not os.path.exists(RESTOCK_ORDERS_FILE):
        return []
    with open(RESTOCK_ORDERS_FILE, 'r') as f:
        return json.load(f)

def save_restock_orders(restock_orders):
    """Persist restocking orders atomically.

    Writing to a temp file and renaming it means a crash mid-write can't leave
    a truncated JSON file that would break the next server start.
    """
    tmp_path = RESTOCK_ORDERS_FILE + '.tmp'
    with open(tmp_path, 'w') as f:
        json.dump(restock_orders, f, indent=2)
        f.write('\n')
    os.replace(tmp_path, RESTOCK_ORDERS_FILE)
