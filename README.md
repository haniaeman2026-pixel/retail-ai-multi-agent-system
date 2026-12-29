# Retail AI: Sales, Feedback and Policy Intelligence (Multi-Agent System)

Analyzes six months of retail sales in five Pakistani cities, classifies customer
reviews, answers policy questions with citations and recommends actions.
Runs fully offline. **No API key and no model download.**

## Quick start

Needs Python 3.10 or newer. Open a terminal in this folder.

Windows:

```bat
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py all
.venv\Scripts\python run.py web
```

macOS / Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py all
.venv/bin/python run.py web
```

Then open http://127.0.0.1:5000. Stop the server with Ctrl+C.

| Command | What it does |
|---|---|
| `run.py all` | Creates the classified CSV, charts, tables and sample responses |
| `run.py web` | Live demo web app (`--port 8000` to change the port) |
| `run.py chat` | Chat in the terminal |
| `run.py ask "Which product generated the highest revenue?"` | One question |
| `-m pytest -q` | Runs the tests (use as `.venv\Scripts\python -m pytest -q`) |

## Architecture

![System architecture](docs/architecture.png)

```
                         User question
                              |
                        ManagerAgent  (intent routing + product/city/month extraction)
        _____________________|______________________________
       |                  |                 |               |
 DataAnalystAgent  ClassificationAgent  KnowledgeAgent  RecommendationAgent
       |                  |                 |               |
  orders + products   reviews          RAG pipeline     uses the other three
                                            |
                        documents -> chunks -> embeddings -> SQLite vector store
```

| File | Purpose |
|---|---|
| `retail_ai/data.py` | Cleaning, EDA, revenue after discount, trends |
| `retail_ai/classify.py` | Review classification and defect rates |
| `retail_ai/rag.py` | Chunking, embeddings, vector store, retrieval, cited answers |
| `retail_ai/agents.py` | The five agents |
| `retail_ai/viz.py` | Twelve charts |
| `retail_ai/web.py`, `retail_ai/static/` | Web app: JSON API plus HTML, CSS and JavaScript interface |

## Outputs (`outputs/`)

`predictions.csv`, `classified_reviews.csv`, `city_performance.csv`,
`channel_performance.csv`, `cancelled_returned.csv`, `feedback_by_category.csv`, `product_performance.csv`, `monthly_trend.csv`,
`product_complaints.csv`, `sample_responses.md` (answers with citations), `charts/`.

## Method and assumptions

- **Cleaning:** 15 exact duplicate orders removed (5,015 to 5,000). No missing values.
- **Revenue:** `units x price x (1 - discount/100)`, **Completed orders only**.
  Cancelled and Returned orders are excluded.
- **Classification:** exact labelled example, then keyword rules, then TF-IDF
  character n-gram similarity to labelled examples. No model training.
- **Defect rate:** defect complaints per 100 delivered (Completed + Returned) orders.
- **Embeddings:** Latent Semantic Analysis (TF-IDF + truncated SVD) with synonym
  expansion, stored in a SQLite vector store and searched by cosine similarity.
- **Answers:** extractive (quoted from the documents), plus explicit time-limit
  rules for return and warranty cases. Unknown terms give "Insufficient information".
- **Priority score:** 50% defect rate, 20% other complaint rate, 30% revenue.

## Labelled examples

`data/examples.csv` holds the 25 official examples. They are used only as
reference examples; none of them is among the 1,200 reviews being classified.

As a check on unseen wording, the rules were first written without these 25
examples and then tested on them: **20 of 25 correct (80%)**. Once the file is
loaded they match themselves, so they cannot be used to measure accuracy.

## Limitations

- The 1,200 reviews contain only 25 distinct sentences. All 25 were checked by hand
  and are labelled correctly, but the rules were written with this data in view, so
  accuracy on new wording will be lower.
- The Manager splits compound questions ("revenue and what is the return policy?")
  and combines the answers, using fixed wording patterns.
- Manager routing and classification are rule based. Unusual phrasing, mixed
  sentiment, or non-English questions may be handled wrongly.
- LSA is a lightweight embedding method, not a neural model. A sentence-transformer
  with ChromaDB or FAISS, and an LLM for answer writing, are natural next steps.
- The strict unknown-word check may refuse a valid question worded unusually.
- Policies do not cover invoice errors, unapplied discounts or late-delivery compensation.

## Live demo script (about 3 minutes)

1. `run.py all`: show the cleaning report, then open `outputs/charts`.
2. `run.py web`: show the Home page, then the Dashboard (click a city to filter it).
3. Open **Agent chat** and click the examples. Point out the **Agent route** panel (delegation)
   and the citation buttons, which open the cited policy passage.
4. Ask "Can a customer replace defective earbuds after 10 days?" to contrast with 5 days.
5. Ask "Do you offer cash on delivery?" to show insufficient-information handling.
