"""Task 3: Manager, Data Analyst, Classification, Knowledge and Recommendation agents."""
import re
from dataclasses import dataclass, field

from .classify import (ReviewClassifier, category_counts, feedback_by_product_category,
                       product_complaints)
from .config import CATEGORIES, DEFECT, POSITIVE
from .data import SalesData
from .rag import RagPipeline

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]


# Everyday wording mapped to the business terms the agents understand.
PHRASES = [
    (r"how much (money )?(did|have|has) (we|the company|the business) (make|made|earn|earned)", "what is the total revenue"),
    (r"how much (did|have) we (sell|sold)", "what are the total sales"),
    (r"\b(earnings|turnover|income|money (we )?(made|earned))\b", "revenue"),
    (r"\bbest[- ]?sell(er|ing)( product| item)?s?\b", "top selling product by units"),
]
# A new question starts after '?' or ';', or at 'and' / 'also' followed by a question word.
SPLIT = re.compile(
    r"(?:\?|;)\s*(?:(?:and|also)\b[\s,]*)?|,?\s+\b(?:and also|and|also)\s+"
    r"(?=(?:what|which|who|how|can|is|are|do|does|show|tell|compare|give)\b)", re.I)


def normalise(query):
    for pattern, replacement in PHRASES:
        query = re.sub(pattern, replacement, query, flags=re.I)
    return query


@dataclass
class Response:
    answer: str
    sources: list = field(default_factory=list)
    trace: list = field(default_factory=list)

    def __str__(self):
        out = self.answer
        if self.sources:
            out += "\n\nSources: " + ", ".join(self.sources)
        return out + "\nAgent trace: " + " -> ".join(self.trace)


def pkr(value):
    return f"PKR {value:,.0f}"


class DataAnalystAgent:
    name = "DataAnalystAgent"

    def __init__(self, data):
        self.data = data

    def handle(self, query, ent):
        q = query.lower()
        product, city, month = ent["product"], ent["city"], ent["month"]
        filters = {"product": product, "city": city, "month": month}
        scope = ", ".join(str(v) for v in filters.values() if v) or "all data"
        if month and not (self.data.orders["month"] == month).any():
            return Response(f"There are no orders for {month}. The data covers January to June 2026.")
        if re.search(r"online|in[- ]store|store sales|channel", q):
            table = self.data.by("channel", product=product, city=city, month=month)
            share = 100 * table.net_revenue / table.net_revenue.sum()
            lines = [f"Online vs store ({scope}, completed orders):"]
            lines += [f"  {n}: {pkr(r.net_revenue)} ({share[n]:.1f}%), {r.orders:,.0f} orders"
                      for n, r in table.iterrows()]
            return Response("\n".join(lines))
        if re.search(r"cancel|returned|return rate|status", q) and not (product or city or month):
            lost, worst = self.data.lost_orders(), self.data.lost_by_product()
            lines = ["Cancelled and returned orders (excluded from revenue):"]
            lines += [f"  {n}: {r.orders:,.0f} orders worth {pkr(r.value)}" for n, r in lost.iterrows()]
            lines.append("Highest share of orders lost: " + ", ".join(
                f"{n} {v:.1f}%" for n, v in worst.lost_rate_pct.head(3).items()))
            return Response("\n".join(lines))
        if re.search(r"cancel|returned|status", q):
            counts = self.data.filtered(completed=False, **filters)["status"].value_counts()
            return Response(f"Order status ({scope}): " + ", ".join(f"{k}: {v:,}" for k, v in counts.items()))
        if re.search(r"trend|monthly|month[- ]?wise|each month|best month|which month", q):
            table = self.data.monthly_trend(product=product, city=city)
            lines = [f"Monthly net revenue ({product or 'all products'}, {city or 'all cities'}):"]
            for m, row in table.iterrows():
                growth = "" if row.growth_pct != row.growth_pct else f" ({row.growth_pct:+.1f}%)"
                lines.append(f"  {m}: {pkr(row.net_revenue)}{growth}")
            lines.append(f"Best month: {table.net_revenue.idxmax()}. Weakest: {table.net_revenue.idxmin()}.")
            return Response("\n".join(lines))
        ranking = re.search(r"top|highest|most|best|lowest|least|worst|rank|compare|by city|by channel|by category|city[- ]?wise|each", q)
        dimension = next((col for word, col in (("cit", "city"), ("channel", "channel"),
                          ("categor", "category"), ("product", "product_name"), ("month", "month"))
                          if re.search(rf"\b{word}", q)), None)
        if ranking and not (product and dimension in (None, "product_name")):
            dimension = dimension or "product_name"
            filters.pop({"city": "city", "month": "month"}.get(dimension, "_"), None)
            table = self.data.by(dimension, **filters)
            by_units = bool(re.search(r"units|quantity|sold|selling", q))
            metric = "units" if by_units else "net_revenue"
            ascending = bool(re.search(r"lowest|least|worst", q))
            table = table.sort_values(metric, ascending=ascending)
            fmt = (lambda v: f"{v:,.0f} units") if by_units else pkr
            label = dimension.replace("_name", "")
            head = (f"{table.index[0]} is the {'lowest' if ascending else 'top'} {label} with "
                    f"{fmt(table[metric].iloc[0])} ({'units sold' if by_units else 'net revenue after discount'}).")
            rows = [f"  {i}. {name}: {fmt(v)}" for i, (name, v) in enumerate(table[metric].head(5).items(), 1)]
            return Response("\n".join([head, *rows]))
        s = self.data.summary(**filters)
        return Response(
            f"Sales summary ({scope}, completed orders only):\n"
            f"  Orders: {s['orders']:,}\n  Units: {s['units']:,}\n  Gross revenue: {pkr(s['gross_revenue'])}\n"
            f"  Discounts: {pkr(s['discounts'])}\n  Revenue after discount: {pkr(s['net_revenue'])}")


class ClassificationAgent:
    name = "ClassificationAgent"

    def __init__(self, data):
        self.data = data
        self.classifier = ReviewClassifier()
        self.classified = self.classifier.classify_reviews(data)
        self.table = product_complaints(self.classified, data)

    def handle(self, query, ent):
        q = query.lower()
        quoted = re.search(r"classify.*?[\"“'](.+)[\"”']", query, re.I) or re.search(r"classify[^:]*:\s*(.+)", query, re.I)
        if quoted:
            label, method, conf = self.classifier.classify(quoted[1])
            return Response(f"Category: {label} (method: {method}, confidence: {conf})")
        df = self.classified
        for key, col in (("product", "product_name"), ("city", "city")):
            if ent[key]:
                df = df[df[col] == ent[key]]
        asked = next((c for c, pat in (("Delivery", r"deliver|courier|late"), (DEFECT, r"defect|faulty|broken"),
                      ("Billing", r"billing|refund|charge"), ("Order Fulfillment", r"fulfil|wrong|missing"),
                      (POSITIVE, r"positive|praise")) if re.search(pat, q)), None)
        if asked == DEFECT and re.search(r"which product|products|rate|most|highest|top", q) and not ent["product"]:
            top = self.table.sort_values("defects", ascending=False)
            rate = self.table.iloc[0]
            lines = [f"{top.index[0]} received the most defect complaints ({top.defects.iloc[0]}).",
                     f"Highest defect complaint rate: {self.table.index[0]} at {rate.defect_rate_pct:.2f} per 100 delivered orders.",
                     "Top 5 by defect rate:"]
            lines += [f"  {r.Index}: {r.defects} complaints, {r.defect_rate_pct:.2f}%"
                      for r in self.table.head(5).itertuples()]
            return Response("\n".join(lines), ["reviews.csv", "orders.csv"])
        if asked and re.search(r"which (city|product)", q):
            col = "city" if "which city" in q else "product_name"
            counts = self.classified[self.classified.category == asked][col].value_counts()
            return Response(f"{counts.index[0]} has the most {asked} reviews ({counts.iloc[0]}).\n" +
                            "\n".join(f"  {k}: {v}" for k, v in counts.head(5).items()), ["reviews.csv"])
        if re.search(r"(across|by|between) (product )?categor|compare.*feedback", q):
            table = feedback_by_product_category(self.classified, self.data)
            lines = ["Review mix by product category (% of that category's reviews):"]
            lines += [f"  {name}: " + ", ".join(f"{c} {v:.0f}%" for c, v in row.items())
                      for name, row in table.iterrows()]
            return Response("\n".join(lines), ["reviews.csv", "products.csv"])
        if re.search(r"most common complaint", q):
            complaints = category_counts(df).drop(POSITIVE)
            return Response(f"The most common complaint category is {complaints.idxmax()} "
                            f"with {complaints.max()} reviews.", ["reviews.csv"])
        counts = category_counts(df)
        scope = ", ".join(v for v in (ent["product"], ent["city"]) if v) or "all reviews"
        lines = [f"Review categories ({scope}, {len(df):,} reviews):"]
        lines += [f"  {c}: {n} ({100 * n / max(len(df), 1):.1f}%)" for c, n in counts.items()]
        focus = asked or counts.drop(POSITIVE).idxmax()
        common = df[df.category == focus].review_text.value_counts().head(3)
        if len(common):
            lines.append(f"Most frequent {focus} comments:")
            lines += [f"  - {text} ({n})" for text, n in common.items()]
        return Response("\n".join(lines), ["reviews.csv"])


class KnowledgeAgent:
    name = "KnowledgeAgent"

    def __init__(self):
        self.rag = RagPipeline()

    def handle(self, query, ent):
        result = self.rag.answer(query)
        answer = result["answer"]
        if result["closest"]:
            answer += "\nClosest documents searched: " + ", ".join(result["closest"])
        return Response(answer, result["sources"])


class RecommendationAgent:
    name = "RecommendationAgent"

    # category -> (suggested action, policy document, word identifying the clause)
    ACTIONS = {
        DEFECT: ("Inspect batches and add pre-dispatch testing for the worst products; replace confirmed "
                 "early defects quickly.", "Warranty_Policy.txt", "seven days"),
        "Delivery": ("Escalate delayed orders to the courier team automatically when the city's delivery "
                     "window is missed; verify addresses at checkout.", "Delivery_Policy.txt", "escalated"),
        "Billing": ("Reconcile duplicate charges daily and track pending refunds against the 5-7 business "
                    "day target.", "Billing_Policy.txt", "refunds take"),
        "Order Fulfillment": ("Add a pick-and-pack checklist with a photo of the parcel contents before "
                              "sealing.", "Order_Fulfillment.txt", "within 48 hours"),
    }

    def __init__(self, analyst, classification, knowledge):
        self.analyst, self.classification, self.knowledge = analyst, classification, knowledge

    def priorities(self):
        """Score = 50% defect rate + 20% other complaint rate + 30% revenue (each scaled 0-1)."""
        table = self.classification.table.copy()
        table["revenue"] = self.analyst.data.by("product_name")["net_revenue"]
        table["other_rate"] = table.complaint_rate_pct - table.defect_rate_pct

        def scale(s):
            spread = s.max() - s.min()
            return (s - s.min()) / spread if spread else s * 0

        table["priority"] = (0.5 * scale(table.defect_rate_pct) + 0.2 * scale(table.other_rate)
                             + 0.3 * scale(table.revenue))
        return table.sort_values("priority", ascending=False)

    def handle(self, query, ent):
        table = self.priorities()
        lines = ["Products management should investigate first:"]
        if ent["product"]:
            table_view = table.loc[[ent["product"]]]
            lines = [f"Assessment for {ent['product']} (rank {table.index.get_loc(ent['product']) + 1} of {len(table)}):"]
        else:
            table_view = table.head(3)
        for i, (name, r) in enumerate(table_view.iterrows(), 1):
            lines.append(f"  {i}. {name}: priority {r.priority:.2f}, defect rate {r.defect_rate_pct:.2f}%, "
                         f"complaint rate {r.complaint_rate_pct:.2f}%, revenue {pkr(r.revenue)}")
        counts = category_counts(self.classification.classified).drop(POSITIVE).sort_values(ascending=False)
        lines.append("\nComplaint patterns and recommended actions:")
        sources = ["orders.csv", "reviews.csv"]
        for category, n in counts.items():
            action, doc, needle = self.ACTIONS[category]
            chunk = self.knowledge.rag.find(doc, needle)
            rows = self.classification.classified
            rows = rows[rows.category == category]
            column = "product_name" if category == DEFECT else "city"
            hotspot = rows[column].value_counts()
            lines.append(f"  - {category} ({n} complaints, most from {hotspot.index[0]}: {hotspot.iloc[0]}): {action}")
            if chunk:
                lines.append(f"    Policy basis: \"{chunk.text}\" [{chunk.citation}]")
                sources.append(chunk.citation)
        complaints_first = bool(re.search(r"complain|feedback|review", query, re.I)) and not re.search(
            r"investigat|which product", query, re.I)
        if complaints_first:
            split = next(i for i, x in enumerate(lines) if x.startswith("\nComplaint patterns"))
            lines = [lines[split].lstrip(), *lines[split + 1:], "", *lines[:split]]
        text = " ".join(c.text.lower() for c in self.knowledge.rag.chunks)
        gaps = [topic for topic, word in (("invoice errors", "invoice"), ("unapplied discounts", "discount"),
                ("compensation for late delivery", "compensation")) if word not in text]
        if gaps:
            lines.append(f"\nPolicy gaps: no document mentions {', '.join(gaps)}.")
        lines.append("Note: actions are suggestions; only the quoted lines are company policy. "
                     "Product defect rates are based on small counts, so confirm with inspection.")
        return Response("\n".join(lines), sources)


class ManagerAgent:
    """Understands the query, extracts entities and delegates to the right agent."""

    name = "ManagerAgent"

    def __init__(self):
        self.data = SalesData()
        self.analyst = DataAnalystAgent(self.data)
        self.classification = ClassificationAgent(self.data)
        self.knowledge = KnowledgeAgent()
        self.recommendation = RecommendationAgent(self.analyst, self.classification, self.knowledge)

    def entities(self, query):
        q = query.lower()
        products = sorted(self.data.products.product_name, key=len, reverse=True)
        product = next((p for p in products if re.search(rf"\b{p.lower()}s?\b", q)), None)
        city = next((c for c in self.data.orders.city.unique() if c.lower() in q), None)
        month = None
        for i, name in enumerate(MONTHS, 1):
            pattern = r"\b(in|during|for) may\b" if name == "may" else rf"\b{name}\b"
            if re.search(pattern, q):
                year = re.search(r"\b20\d\d\b", q)
                month = f"{year[0] if year else 2026}-{i:02d}"
                break
        return {"product": product, "city": city, "month": month}

    def business_summary(self):
        """Combine the answers of several agents into one overview."""
        data, table = self.data, self.classification.table
        s, trend = data.summary(), data.monthly_trend()
        top = data.by("product_name").head(5)
        city, channel = data.by("city"), data.by("channel")
        complaints = category_counts(self.classification.classified).drop(POSITIVE)
        first = self.recommendation.priorities().head(3)
        lost = data.lost_orders()
        lines = [
            "Business performance summary",
            f"  Revenue after discount: {pkr(s['net_revenue'])} from {s['orders']:,} completed orders",
            f"  Discounts given: {pkr(s['discounts'])}",
            f"  Best month: {trend.net_revenue.idxmax()} ({pkr(trend.net_revenue.max())}); "
            f"weakest: {trend.net_revenue.idxmin()} ({pkr(trend.net_revenue.min())})",
            "  Top five products: " + ", ".join(f"{n} ({pkr(v)})" for n, v in top.net_revenue.items()),
            f"  Leading city: {city.index[0]} ({pkr(city.net_revenue.iloc[0])})",
            f"  Leading channel: {channel.index[0]} ({pkr(channel.net_revenue.iloc[0])})",
            "  Lost orders: " + ", ".join(f"{n} {r.orders:,.0f} ({pkr(r.value)})" for n, r in lost.iterrows()),
            f"  Most common complaint: {complaints.idxmax()} ({complaints.max()} reviews)",
            f"  Highest defect complaint rate: {table.index[0]} ({table.defect_rate_pct.iloc[0]:.2f} per 100)",
            "  Investigate first: " + ", ".join(first.index),
        ]
        chain = [self.name, self.analyst.name, self.classification.name,
                 self.recommendation.name, self.name]
        return Response("\n".join(lines), ["orders.csv", "products.csv", "reviews.csv"], chain)

    def route(self, query):
        q = query.lower()
        if re.search(r"^\s*classify", q):
            return self.classification
        if re.search(r"recommend|investigat|improve|priorit|should (management|we|the company)|suggest|action plan|strategy", q):
            return self.recommendation
        if re.search(r"cancell?ed|returned (orders|products)|return rate", q) and not re.search(r"can |policy", q):
            return self.analyst
        policy = re.search(r"policy|policies|warranty|guarantee|can (a|the) customer|can i\b|how long|how do|how can|"
                           r"replace|repair|eligib|proof of purchase|refunds? take|within \w+ (days|hours)|"
                           r"what happens|escalat|do you|does the company", q)
        if policy:
            return self.knowledge
        if re.search(r"complain|review|feedback|defect|categor\w* of (review|complaint)", q):
            return self.classification
        if re.search(r"revenue|sales|sold|selling|units|orders?\b|trend|discount|top|best|perform|month|channel|cancel|online|store|returned|city", q):
            if not re.search(r"wrong|missing|return|refund|deliver", q) or re.search(r"revenue|sales|sold|how many", q):
                return self.analyst
        return self.knowledge

    def ask(self, query):
        """Answer one question, or split a compound one and combine the answers."""
        query = (query or "").strip()[:500]
        if not query:
            return Response("Please type a question.", trace=[self.name])
        parts = [p.strip(" ,.") for p in SPLIT.split(query) if p and len(p.split()) > 2][:4]
        if len(parts) < 2:
            return self._ask_one(query)
        answers, sources, trace, previous = [], [], [self.name], None
        for number, part in enumerate(parts, 1):
            question = part
            if previous and re.search(r"\b(it|its|that product)\b", part, re.I):
                # "it" means the product named in the previous question or answer.
                question = re.sub(r"\b(its|it|that product)\b", previous, part, flags=re.I)
            reply = self._ask_one(question)
            previous = (self.entities(question)["product"]
                        or self.entities(reply.answer.split("\n")[0])["product"] or previous)
            answers.append(f"{number}. {part[0].upper() + part[1:]}?\n{reply.answer}")
            sources += [s for s in reply.sources if s not in sources]
            trace += [a for a in reply.trace if a not in trace]
        return Response("\n\n".join(answers), sources, trace + [self.name])

    def _ask_one(self, query):
        query = normalise(query)
        if re.search(r"(overall|business|performance)\b.*\bsummary|summar\w+.*\b(business|performance)", query, re.I):
            return self.business_summary()
        agent = self.route(query)
        response = agent.handle(query, self.entities(query))
        chain = [self.name]
        if agent is self.recommendation:
            chain += [self.analyst.name, self.classification.name, self.knowledge.name]
        if agent is self.analyst:
            response.sources = ["orders.csv", "products.csv"]
        response.trace = chain + [agent.name]
        return response
