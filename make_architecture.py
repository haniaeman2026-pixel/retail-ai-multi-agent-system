"""Draws docs/architecture.png."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

BOXES = {
    "user": (6, 9.2, "User\n(web app / command line)", "#e5e7eb"),
    "manager": (6, 7.6, "Manager Agent\nintent, delegation, combining", "#c7d7fe"),
    "analyst": (1.6, 5.6, "Data Analyst Agent", "#bae6fd"),
    "classify": (4.5, 5.6, "Classification Agent", "#fecdd3"),
    "knowledge": (7.5, 5.6, "Knowledge Agent", "#bbf7d0"),
    "recommend": (10.4, 5.6, "Recommendation Agent", "#fde68a"),
    "sales": (1.6, 3.8, "orders.csv + products.csv\ncleaning and metrics", "#f8fafc"),
    "reviews": (4.5, 3.8, "reviews.csv + examples.csv\nrules + similarity", "#f8fafc"),
    "rag": (7.5, 3.8, "Retrieval\ncosine similarity", "#f8fafc"),
    "store": (7.5, 2.2, "SQLite vector store", "#f8fafc"),
    "docs": (7.5, 0.6, "6 documents\nchunking + LSA embeddings", "#f8fafc"),
}
ARROWS = [("user", "manager"), ("manager", "analyst"), ("manager", "classify"), ("manager", "knowledge"),
          ("manager", "recommend"), ("analyst", "sales"), ("classify", "reviews"), ("knowledge", "rag"),
          ("rag", "store"), ("docs", "store")]

fig, ax = plt.subplots(figsize=(12, 9))
ax.set(xlim=(0, 12), ylim=(0, 10))
ax.axis("off")
for start, end in ARROWS:
    (x1, y1), (x2, y2) = BOXES[start][:2], BOXES[end][:2]
    down = -0.45 if y2 < y1 else 0.45
    ax.annotate("", xy=(x2, y2 - down), xytext=(x1, y1 + down), arrowprops={"arrowstyle": "->", "color": "#475569"})
for x, y, label, color in BOXES.values():
    ax.text(x, y, label, ha="center", va="center", fontsize=10,
            bbox={"boxstyle": "round,pad=0.8", "fc": color, "ec": "#475569"})
ax.text(10.4, 4.5, "uses the Analyst, Classification\nand Knowledge agents", ha="center", fontsize=9, color="#475569")
ax.set_title("System architecture", fontsize=15)
out = Path(__file__).parent / "docs" / "architecture.png"
out.parent.mkdir(exist_ok=True)
fig.savefig(out, dpi=130, bbox_inches="tight")
print("Saved", out)
