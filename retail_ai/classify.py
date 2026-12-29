"""Task 1: review classification (rules first, TF-IDF nearest example as fallback).

No model training is needed. Rules give explainable labels; text that matches
no rule is labelled by its most similar labelled example.
"""
import re

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .config import CATEGORIES, DATA_DIR, DEFECT, POSITIVE

# Each pattern that matches adds one point to its category.
RULES = {
    "Delivery": [
        r"\bcourier\b", r"\btracking\b", r"\bpostponed\b", r"\bdelayed?\b",
        r"\blate\b", r"wrong address", r"\bshipping\b", r"never arrived",
        r"\brider\b", r"never showed up", r"not (arrived|delivered|received my parcel)",
    ],
    "Product Defect": [
        r"\bcracked\b", r"\b(broke|broken|breaks)\b", r"\bdefect\w*", r"\bdamaged\b",
        r"\boverheat\w*", r"switching off", r"stopped working",
        r"(not|n't) work\w*", r"\bfaulty\b", r"\bmalfunction\w*",
    ],
    "Billing": [
        r"\brefund\w*", r"\bcharged?\b", r"\binvoice\b", r"\bbill(ed|ing)?\b",
        r"\bpayment\b", r"discount was not", r"\bfee\b",
    ],
    "Order Fulfillment": [
        r"\bmissing\b(?!.*\b(bill|refund)\b)", r"wrong (product|item)",
        r"different (colou?r|product|item|model|size)", r"box was empty",
        r"empty (box|package)", r"\bincomplete\b",
    ],
    "Positive Feedback": [
        r"\bperfect\w*", r"\bexcellent\b", r"\bgreat\b", r"\bsatisfied\b",
        r"\bhappy\b", r"\blove[ds]?\b", r"purchase again", r"\bamazing\b",
        r"\bgood\b", r"works well",
    ],
}
NEGATION = re.compile(r"\b(not|never|no)\b|n't")


def load_examples():
    """Labelled examples from data/examples.csv. They are reference examples only
    and are not part of the reviews being classified."""
    df = pd.read_csv(DATA_DIR / "examples.csv")
    df = df.rename(columns={"label": "category"})[["review_text", "category"]]
    unknown = set(df.category) - set(CATEGORIES)
    if unknown:
        raise ValueError(f"Unknown labels in examples.csv: {sorted(unknown)}")
    return df


class ReviewClassifier:
    def __init__(self):
        self.examples = load_examples()
        self.exact = {
            self._norm(t): c
            for t, c in zip(self.examples["review_text"], self.examples["category"])
        }
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
        self.matrix = self.vectorizer.fit_transform(self.examples["review_text"])

    @staticmethod
    def _norm(text):
        return re.sub(r"\s+", " ", str(text).lower()).strip(" .!")

    def classify(self, text):
        """Return (category, method, confidence between 0 and 1)."""
        low = self._norm(text)
        if low in self.exact:
            return self.exact[low], "example", 1.0
        scores = {c: sum(bool(re.search(p, low)) for p in pats) for c, pats in RULES.items()}
        if NEGATION.search(low):
            scores[POSITIVE] = 0
        total = sum(scores.values())
        if total:
            # Complaints outrank praise on ties ("great but broken").
            best = max(CATEGORIES, key=lambda c: (scores[c], c != POSITIVE))
            return best, "rule", round(scores[best] / total, 2)
        sims = cosine_similarity(self.vectorizer.transform([low]), self.matrix)[0]
        i = int(sims.argmax())
        return self.examples["category"].iloc[i], "similarity", round(float(sims[i]), 2)

    def classify_reviews(self, data):
        """Classify all reviews and attach product, city and order information."""
        out = data.reviews.copy()
        results = [self.classify(t) for t in out["review_text"]]
        out["category"], out["method"], out["confidence"] = map(list, zip(*results))
        cols = ["order_id", "product_name", "city", "channel"]
        return out.merge(data.orders[cols], on="order_id", how="left", validate="m:1")


def category_counts(classified):
    return classified["category"].value_counts().reindex(CATEGORIES, fill_value=0)


def product_complaints(classified, data):
    """Per-product complaint table.

    defect_rate_pct = defect complaints per 100 delivered orders
    (Completed + Returned). Cancelled orders were never delivered.
    """
    delivered = data.orders[data.orders["status"] != "Cancelled"]
    table = pd.DataFrame({"delivered_orders": delivered.groupby("product_name").size()})
    grouped = classified.groupby("product_name")
    table["reviews"] = grouped.size()
    table["defects"] = classified[classified["category"] == DEFECT].groupby("product_name").size()
    table["complaints"] = classified[classified["category"] != POSITIVE].groupby("product_name").size()
    table = table.fillna(0).astype(int)
    table["defect_rate_pct"] = 100 * table["defects"] / table["delivered_orders"].clip(lower=1)
    table["defect_share_of_reviews_pct"] = 100 * table["defects"] / table["reviews"].clip(lower=1)
    table["complaint_rate_pct"] = 100 * table["complaints"] / table["delivered_orders"].clip(lower=1)
    return table.sort_values(["defect_rate_pct", "defects"], ascending=False)


def feedback_by_product_category(classified, data):
    """Share (%) of each review category within each product category."""
    lookup = data.products.set_index("product_name")["category"]
    table = pd.crosstab(classified["product_name"].map(lookup), classified["category"], normalize="index")
    table.index.name = "product_category"
    return (100 * table).reindex(columns=CATEGORIES, fill_value=0)
