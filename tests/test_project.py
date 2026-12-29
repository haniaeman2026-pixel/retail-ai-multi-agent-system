import pandas as pd
import pytest

from retail_ai.agents import ManagerAgent
from retail_ai.config import CATEGORIES
from retail_ai.data import clean_orders, load_raw
from retail_ai.web import create_app


@pytest.fixture(scope="module")
def manager():
    return ManagerAgent()


def test_cleaning_removes_duplicates():
    orders = load_raw()[0]
    clean, report = clean_orders(orders)
    assert report["exact_duplicates_removed"] == 15
    assert len(clean) == 5000 and clean.order_id.is_unique


def test_revenue_matches_independent_calculation(manager):
    orders, products, _ = load_raw()
    df = orders.drop_duplicates().merge(products, on="product_id")
    df = df[df.status == "Completed"]
    expected = (df.units * df.price_pkr * (1 - df.discount_pct / 100)).sum()
    assert manager.data.summary()["net_revenue"] == pytest.approx(expected)


def test_every_review_is_classified(manager):
    classified = manager.classification.classified
    assert len(classified) == 1200
    assert set(classified.category) <= set(CATEGORIES)
    assert classified.product_name.notna().all()


@pytest.mark.parametrize("text,label", [
    ("The courier never contacted me.", "Delivery"),
    ("Tracking stopped updating.", "Delivery"),
    ("The parcel arrived at the wrong address.", "Delivery"),
    ("The product keeps switching off.", "Product Defect"),
    ("My discount was not applied.", "Billing"),
    ("An accessory was missing.", "Order Fulfillment"),
    ("I received a different colour.", "Order Fulfillment"),
    ("Great value for money.", "Positive Feedback"),
    ("Great sound but it broke after a day", "Product Defect"),
])
def test_classifier(manager, text, label):
    assert manager.classification.classifier.classify(text)[0] == label


@pytest.mark.parametrize("question,agent,expected", [
    ("Which product generated the highest revenue?", "DataAnalystAgent", "Cooler"),
    ("Which product received the most defect complaints?", "ClassificationAgent", "Earbuds"),
    ("What is the total revenue of the company?", "DataAnalystAgent", "96,508,360"),
    ("Which city has the highest sales?", "DataAnalystAgent", "Karachi"),
    ("Which product has the highest defect complaint rate?", "ClassificationAgent", "Earbuds at"),
    ("What is the company's return policy?", "KnowledgeAgent", "14 days"),
    ("What is the warranty period for earbuds?", "KnowledgeAgent", "six months"),
    ("Can a customer return an opened product?", "KnowledgeAgent", "opened earbuds"),
    ("Generate an overall business performance summary.", "ManagerAgent", "Top five products"),
    ("Compare online and store sales", "DataAnalystAgent", "Online"),
    ("Analyze cancelled and returned orders", "DataAnalystAgent", "excluded from revenue"),
    ("What is the company's refund policy?", "KnowledgeAgent", "5-7 business days"),
    ("Which products should management investigate first?", "RecommendationAgent", "Earbuds"),
    ("Can a customer replace defective earbuds after five days?", "KnowledgeAgent", "Yes."),
    ("Can a customer replace defective earbuds after 10 days?", "KnowledgeAgent", "No replacement"),
    ("Can I return unopened headphones after 20 days?", "KnowledgeAgent", "past the 14-day"),
    ("What is the warranty on headphones?", "KnowledgeAgent", "six months"),
    ("What happens if I am charged twice?", "KnowledgeAgent", "Duplicate charges"),
    ("Analyze customer complaints and recommend improvements based on company policies.",
     "RecommendationAgent", "Policy basis"),
])
def test_agents(manager, question, agent, expected):
    response = manager.ask(question)
    assert response.trace[-1] == agent
    assert expected in response.answer


@pytest.mark.parametrize("question", [
    "What is the salary of employees?",
    "Do you offer cash on delivery?",
    "Do you deliver to Quetta?",
])
def test_insufficient_information(manager, question):
    response = manager.ask(question)
    assert "Insufficient information" in response.answer and not response.sources


def test_policy_answers_cite_sources(manager):
    response = manager.ask("What is the delivery policy?")
    assert response.sources and all(s.startswith("Delivery_Policy.txt#") for s in response.sources)


def test_web_app():
    client = create_app().test_client()
    assert client.get("/").status_code == 200
    reply = client.post("/api/ask", json={"question": "What is the refund policy?"}).get_json()
    assert reply["sources"]
    assert client.post("/api/ask", data="junk").status_code == 200
    assert client.get("/charts/07_monthly_trend.png").status_code == 200


def test_predictions_file():
    import run
    run.build_outputs()
    from retail_ai.config import OUTPUT_DIR
    predictions = pd.read_csv(OUTPUT_DIR / "predictions.csv")
    assert list(predictions.columns) == ["review_id", "predicted_label"]
    assert len(predictions) == 1200 and set(predictions.predicted_label) <= set(CATEGORIES)


def test_examples_are_not_evaluated():
    reviews = load_raw()[2]
    from retail_ai.classify import load_examples
    assert not reviews.review_text.isin(load_examples().review_text).any()


def test_two_questions_are_combined(manager):
    r = manager.ask("What is the total revenue and what is the return policy?")
    assert "96,508,360" in r.answer and "14 days" in r.answer
    assert {"DataAnalystAgent", "KnowledgeAgent"} <= set(r.trace)
    assert any(s.startswith("Return_Policy") for s in r.sources)


def test_pronoun_follows_previous_answer(manager):
    r = manager.ask("Which product generated the highest revenue and what is its warranty?")
    assert "Cooler warranty: twelve months" in r.answer


@pytest.mark.parametrize("question", [
    "How much money did we make?", "What are our total earnings?", "What is the company turnover?",
])
def test_everyday_wording(manager, question):
    assert "96,508,360" in manager.ask(question).answer


@pytest.mark.parametrize("question", [
    "Analyze customer complaints and recommend improvements.",
    "Compare online and store sales",
    "Can a customer replace defective earbuds after five days?",
])
def test_single_questions_are_not_split(manager, question):
    assert not manager.ask(question).answer.startswith("1. ")
