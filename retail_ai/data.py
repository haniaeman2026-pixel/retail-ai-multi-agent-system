"""Task 1: data loading, cleaning, exploratory analysis and business metrics."""
import pandas as pd

from .config import DATA_DIR


def load_raw():
    orders = pd.read_csv(DATA_DIR / "orders.csv")
    products = pd.read_csv(DATA_DIR / "products.csv")
    reviews = pd.read_csv(DATA_DIR / "reviews.csv")
    return orders, products, reviews


def clean_orders(orders):
    """Remove duplicates and invalid rows. Returns (clean_frame, report)."""
    report = {"raw_rows": len(orders)}
    df = orders.copy()
    for col in ("city", "channel", "status"):
        df[col] = df[col].astype(str).str.strip().str.title()
    before = len(df)
    df = df.drop_duplicates()
    report["exact_duplicates_removed"] = before - len(df)
    before = len(df)
    df = df.drop_duplicates(subset="order_id", keep="first")
    report["duplicate_order_ids_removed"] = before - len(df)

    report["missing_values"] = int(df.isna().sum().sum())
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    for col in ("order_id", "product_id", "units", "discount_pct"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    before = len(df)
    df = df.dropna()
    df = df[(df["units"] > 0) & df["discount_pct"].between(0, 100)]
    report["invalid_rows_removed"] = before - len(df)
    report["clean_rows"] = len(df)
    return df.reset_index(drop=True), report


class SalesData:
    """Cleaned data joined with product prices.

    Revenue rule: net revenue counts only 'Completed' orders, after discount.
    'Cancelled' and 'Returned' orders are reported separately.
    """

    def __init__(self):
        orders, products, reviews = load_raw()
        self.products = products
        self.reviews = reviews.drop_duplicates(subset="review_id").dropna(
            subset=["review_text"]
        )
        clean, self.cleaning_report = clean_orders(orders)
        df = clean.merge(products, on="product_id", how="left", validate="m:1")
        unknown = df["product_name"].isna()
        self.cleaning_report["unknown_product_rows_removed"] = int(unknown.sum())
        df = df[~unknown].copy()
        df["gross_revenue"] = df["units"] * df["price_pkr"]
        df["discount_amount"] = df["gross_revenue"] * df["discount_pct"] / 100
        df["revenue_after_discount"] = df["gross_revenue"] - df["discount_amount"]
        df["month"] = df["order_date"].dt.strftime("%Y-%m")
        self.orders = df
        self.completed = df[df["status"] == "Completed"]

    def filtered(self, product=None, city=None, month=None, completed=True):
        df = self.completed if completed else self.orders
        if product:
            df = df[df["product_name"] == product]
        if city:
            df = df[df["city"] == city]
        if month:
            df = df[df["month"] == month]
        return df

    def summary(self, **filters):
        df = self.filtered(**filters)
        return {
            "orders": int(len(df)),
            "units": int(df["units"].sum()),
            "gross_revenue": float(df["gross_revenue"].sum()),
            "discounts": float(df["discount_amount"].sum()),
            "net_revenue": float(df["revenue_after_discount"].sum()),
        }

    def by(self, column, **filters):
        """Aggregate completed orders by a column, highest net revenue first."""
        df = self.filtered(**filters)
        return (
            df.groupby(column)
            .agg(
                orders=("order_id", "count"),
                units=("units", "sum"),
                gross_revenue=("gross_revenue", "sum"),
                discounts=("discount_amount", "sum"),
                net_revenue=("revenue_after_discount", "sum"),
            )
            .sort_values("net_revenue", ascending=False)
        )

    def monthly_trend(self, **filters):
        table = self.by("month", **filters).sort_index()
        table["growth_pct"] = table["net_revenue"].pct_change() * 100
        return table

    def lost_orders(self):
        """Cancelled and returned orders: counts and value after discount."""
        lost = self.orders[self.orders["status"] != "Completed"]
        return lost.groupby("status").agg(orders=("order_id", "count"),
                                          value=("revenue_after_discount", "sum"))

    def lost_by_product(self):
        table = self.orders.pivot_table(index="product_name", columns="status",
                                        values="order_id", aggfunc="count", fill_value=0)
        table["lost_rate_pct"] = 100 * (table["Cancelled"] + table["Returned"]) / table.sum(axis=1)
        return table.sort_values("lost_rate_pct", ascending=False)

    def status_counts(self):
        return self.orders["status"].value_counts()
