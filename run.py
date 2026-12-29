"""Command line entry point.

    python run.py all               build all outputs
    python run.py ask "question"    ask one question
    python run.py chat              interactive chat
    python run.py web               live demo at http://127.0.0.1:5000
"""
import argparse
import sys

from retail_ai.agents import ManagerAgent
from retail_ai.classify import feedback_by_product_category
from retail_ai.config import OUTPUT_DIR
from retail_ai.viz import create_charts
from retail_ai.web import create_app


EXAMPLES = [
    "What is the total revenue of the company?",
    "Which product generated the highest revenue?",
    "Which city has the highest sales?",
    "Which product has the highest defect complaint rate?",
    "What is the company's return policy?",
    "What is the warranty period for earbuds?",
    "Can a customer return an opened product?",
    "Which products should management investigate first?",
    "Analyze customer complaints and recommend improvements.",
    "Generate an overall business performance summary.",
    "Compare online and store sales",
    "Can a customer replace defective earbuds after five days?",
]


def build_outputs():
    manager = ManagerAgent()
    data, clf = manager.data, manager.classification
    OUTPUT_DIR.mkdir(exist_ok=True)
    clf.classified.to_csv(OUTPUT_DIR / "classified_reviews.csv", index=False, encoding="utf-8")
    data.by("product_name").round(2).to_csv(OUTPUT_DIR / "product_performance.csv")
    data.monthly_trend().round(2).to_csv(OUTPUT_DIR / "monthly_trend.csv")
    clf.table.round(3).to_csv(OUTPUT_DIR / "product_complaints.csv")
    clf.classified[["review_id", "category"]].rename(columns={"category": "predicted_label"}).to_csv(
        OUTPUT_DIR / "predictions.csv", index=False, encoding="utf-8")
    data.by("city").round(2).to_csv(OUTPUT_DIR / "city_performance.csv")
    data.by("channel").round(2).to_csv(OUTPUT_DIR / "channel_performance.csv")
    data.lost_by_product().round(2).to_csv(OUTPUT_DIR / "cancelled_returned.csv")
    feedback_by_product_category(clf.classified, data).round(2).to_csv(OUTPUT_DIR / "feedback_by_category.csv")
    charts = create_charts(data, clf.classified, clf.table)

    lines = ["# Agent and RAG responses with citations", ""]
    for question in [*EXAMPLES, "What is the salary of employees?"]:
        r = manager.ask(question)
        lines += [f"## {question}", "", "```text", str(r), "```", ""]
    (OUTPUT_DIR / "sample_responses.md").write_text("\n".join(lines), encoding="utf-8")

    print("Data cleaning:", data.cleaning_report)
    print(f"Net revenue after discount: PKR {data.summary()['net_revenue']:,.0f}")
    print(f"Classified reviews: {len(clf.classified)}   Charts: {len(charts)}")
    print(f"Outputs written to: {OUTPUT_DIR}")


def main():
    parser = argparse.ArgumentParser(description="Retail multi-agent AI system")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("all")
    ask = sub.add_parser("ask")
    ask.add_argument("question", nargs="+")
    sub.add_parser("chat")
    web = sub.add_parser("web")
    web.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()

    if args.command == "ask":
        print(ManagerAgent().ask(" ".join(args.question)))
    elif args.command == "chat":
        manager = ManagerAgent()
        print("Ask a question (type 'exit' to quit).")
        while True:
            try:
                question = input("\nYou: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if question.lower() in {"exit", "quit"}:
                break
            print(manager.ask(question))
    elif args.command == "web":
        print(f"Open http://127.0.0.1:{args.port} in your browser. Press Ctrl+C to stop.")
        create_app().run(host="127.0.0.1", port=args.port, debug=False)
    else:
        build_outputs()


if __name__ == "__main__":
    sys.exit(main())
