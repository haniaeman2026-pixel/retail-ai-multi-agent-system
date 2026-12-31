import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
KB_DIR = DATA_DIR / "knowledge_base"

if os.environ.get("VERCEL"):
    OUTPUT_DIR = Path("/tmp/retailmind-ai")
else:
    OUTPUT_DIR = ROOT / "outputs"

CHART_DIR = OUTPUT_DIR / "charts"
VECTOR_DB = OUTPUT_DIR / "vector_store.db"

CATEGORIES = [
    "Delivery",
    "Product Defect",
    "Billing",
    "Order Fulfillment",
    "Positive Feedback",
]

DEFECT = "Product Defect"
POSITIVE = "Positive Feedback"
