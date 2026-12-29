"""Live demo web app: a JSON API plus a static HTML/CSS/JS interface (works offline)."""
from flask import Flask, abort, jsonify, request, send_from_directory

from .agents import ManagerAgent
from .classify import category_counts
from .config import CATEGORIES, CHART_DIR, DEFECT
from .viz import create_charts

PAGE_SIZE = 20


def records(frame):
    return frame.to_dict(orient="records")


def create_app():
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    manager = ManagerAgent()
    data = manager.data
    classification = manager.classification
    classified = classification.classified
    rag = manager.knowledge.rag
    charts = create_charts(data, classified, classification.table)

    def json_body():
        body = request.get_json(silent=True)
        return body if isinstance(body, dict) else {}

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/overview")
    def overview():
        city = request.args.get("city") or None
        if city and city not in set(data.orders.city):
            abort(400)
        trend = data.monthly_trend(city=city)
        reviews = classified[classified.city == city] if city else classified
        priorities = manager.recommendation.priorities().head(4)
        return jsonify(
            cities=sorted(data.orders.city.unique()),
            summary=data.summary(city=city),
            monthly=[{"label": m, "value": float(v)} for m, v in trend.net_revenue.items()],
            products=[{"label": n, "value": float(v)} for n, v in
                      data.by("product_name", city=city).net_revenue.items()],
            categories=[{"label": c, "value": int(v)} for c, v in category_counts(reviews).items()],
            priorities=[{"product": n, "score": float(r.priority), "defect_rate": float(r.defect_rate_pct),
                         "complaint_rate": float(r.complaint_rate_pct)} for n, r in priorities.iterrows()],
            city_revenue=[{"label": n, "value": float(v)} for n, v in data.by("city").net_revenue.items()],
            channels=[{"label": n, "value": float(v)} for n, v in
                      data.by("channel", city=city).net_revenue.items()],
            statuses=[{"label": n, "value": int(v)} for n, v in
                      data.filtered(city=city, completed=False)["status"].value_counts().items()],
            charts=[p.name for p in charts],
            reviews=int(len(reviews)),
        )

    @app.get("/api/products")
    def products():
        table = manager.recommendation.priorities().join(
            data.by("product_name")[["units"]]).join(
            data.products.set_index("product_name")[["category", "price_pkr"]])
        table.index.name = "product"
        return jsonify(records(table.reset_index()))

    @app.get("/api/reviews")
    def reviews():
        df = classified
        category = request.args.get("category", "")
        product = request.args.get("product", "")
        text = request.args.get("q", "").strip()
        if category:
            df = df[df.category == category]
        if product:
            df = df[df.product_name == product]
        if text:
            df = df[df.review_text.str.contains(text, case=False, regex=False)]
        pages = max(1, -(-len(df) // PAGE_SIZE))
        page = min(max(request.args.get("page", 1, type=int), 1), pages)
        rows = df.iloc[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
        return jsonify(total=int(len(df)), page=page, pages=pages, categories=CATEGORIES,
                       products=list(data.products.product_name), rows=records(rows))

    @app.get("/api/reviews.csv")
    def download():
        return app.response_class(
            classified.to_csv(index=False), mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=classified_reviews.csv"})

    @app.post("/api/classify")
    def classify():
        text = str(json_body().get("text", "")).strip()[:500]
        if not text:
            return jsonify(error="Type a review first."), 400
        label, method, confidence = classification.classifier.classify(text)
        return jsonify(category=label, method=method, confidence=confidence, is_defect=label == DEFECT)

    @app.get("/api/documents")
    def documents():
        docs = {}
        for chunk in rag.chunks:
            docs.setdefault(chunk.source, []).append(
                {"id": chunk.chunk_id, "citation": chunk.citation, "text": chunk.text})
        return jsonify(docs)

    @app.get("/api/search")
    def search():
        query = request.args.get("q", "").strip()[:500]
        hits = rag.retrieve(query, k=5) if query else []
        return jsonify([{"citation": c.citation, "source": c.source, "text": c.text, "score": round(s, 3)}
                        for c, s in hits if s > 0])

    @app.post("/api/ask")
    def ask():
        r = manager.ask(str(json_body().get("question", "")))
        return jsonify(answer=r.answer, sources=r.sources, trace=r.trace)

    @app.get("/charts/<path:name>")
    def chart(name):
        if not name.endswith(".png"):
            abort(404)
        return send_from_directory(CHART_DIR, name)

    return app
