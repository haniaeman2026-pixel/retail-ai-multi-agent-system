"""Task 1: charts saved as PNG files."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from .classify import category_counts, feedback_by_product_category
from .config import CHART_DIR, DEFECT

BLUE, RED = "#2a6fbb", "#c8553d"
MILLIONS = FuncFormatter(lambda v, _: f"{v / 1e6:g}M")


def _save(fig, name):
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(CHART_DIR / name, dpi=130)
    plt.close(fig)
    return CHART_DIR / name


def _barh(series, title, xlabel, name, color=BLUE, money=False):
    fig, ax = plt.subplots(figsize=(9, 5.5))
    s = series.sort_values()
    ax.barh(s.index.astype(str), s.values, color=color)
    ax.set(title=title, xlabel=xlabel)
    if money:
        ax.xaxis.set_major_formatter(MILLIONS)
    ax.spines[["top", "right"]].set_visible(False)
    return _save(fig, name)


def create_charts(data, classified, complaints):
    paths = [
        _barh(data.by("product_name").net_revenue, "Net revenue by product", "PKR",
              "01_revenue_by_product.png", money=True),
        _barh(data.by("product_name").units, "Units sold by product", "Units", "02_units_by_product.png"),
        _barh(data.by("city").net_revenue, "Net revenue by city", "PKR", "03_revenue_by_city.png", money=True),
        _barh(data.by("category").net_revenue, "Net revenue by category", "PKR",
              "04_revenue_by_category.png", money=True),
        _barh(category_counts(classified), "Reviews by category", "Reviews", "05_review_categories.png"),
        _barh(complaints.defect_rate_pct, "Defect complaints per 100 delivered orders", "Rate (%)",
              "06_defect_rate.png", RED),
    ]
    trend = data.monthly_trend()
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(trend.index, trend.net_revenue, marker="o", color=BLUE)
    ax.set(title="Monthly net revenue (after discount)", ylabel="PKR")
    ax.set_ylim(0, trend.net_revenue.max() * 1.15)
    ax.yaxis.set_major_formatter(MILLIONS)
    paths.append(_save(fig, "07_monthly_trend.png"))

    cross = classified[classified.category != "Positive Feedback"].groupby(["city", "category"]).size().unstack(fill_value=0)
    fig, ax = plt.subplots(figsize=(9, 5))
    cross.plot(kind="bar", stacked=True, ax=ax, rot=0)
    ax.set(title="Complaints by city and category", xlabel="", ylabel="Reviews")
    ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1))
    paths.append(_save(fig, "08_complaints_by_city.png"))

    status = data.status_counts()
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(status.index, status.values, color=BLUE)
    ax.set(title="Orders by status", ylabel="Orders")
    paths.append(_save(fig, "09_order_status.png"))
    paths.append(_barh(data.by("channel").net_revenue, "Online vs store net revenue", "PKR",
                       "10_online_vs_store.png", money=True))
    paths.append(_barh(data.lost_by_product().lost_rate_pct, "Cancelled or returned orders by product",
                       "% of orders", "11_lost_orders.png", RED))
    fig, ax = plt.subplots(figsize=(10, 5))
    feedback_by_product_category(classified, data).plot(kind="barh", stacked=True, ax=ax)
    ax.set(title="Customer feedback by product category", xlabel="% of reviews", ylabel="")
    ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1))
    paths.append(_save(fig, "12_feedback_by_category.png"))
    return paths
