 
<div align="center">

<!-- PREMIUM ANIMATED PROJECT HEADER -->

<img src="https://capsule-render.vercel.app/api?type=waving&height=230&color=0:101827,50:172B4D,100:2563EB&text=RetailMind%20AI&fontSize=58&fontColor=FFFFFF&fontAlignY=40&desc=Enterprise%20Retail%20Intelligence%20Platform&descAlignY=60&descSize=17&animation=fadeIn" width="100%" />

<br/>

### Intelligent Retail Analytics · Knowledge Retrieval · Multi-Agent Decision Support

<p>
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" />
  <img src="https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB" />
  <img src="https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white" />
  <img src="https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white" />
</p>

<p>
  <img src="https://img.shields.io/badge/AI-Multi--Agent%20System-2563EB?style=flat-square" />
  <img src="https://img.shields.io/badge/RAG-Semantic%20Retrieval-0F766E?style=flat-square" />
  <img src="https://img.shields.io/badge/Status-Portfolio%20Project-334155?style=flat-square" />
</p>

</div>

---

## 01 · Project Overview

**RetailMind AI** is an AI-powered retail intelligence platform designed to help retail businesses understand their sales performance, analyze customer feedback, retrieve information from business documents, and generate structured business insights.

The platform combines data analytics, customer review classification, Retrieval-Augmented Generation (RAG) concepts, and a multi-agent architecture into one integrated application.

Instead of treating sales data, customer feedback, and business policies as separate information sources, RetailMind AI brings them together to support more informed business decisions.

## 02 · Business Problem

Retail businesses generate large amounts of information through orders, products, customer reviews, and internal policy documents.

However, this information can be difficult to analyze consistently.

RetailMind AI addresses four key challenges:

- **Sales Visibility:** Understanding revenue trends and product performance.
- **Customer Feedback:** Organizing reviews into meaningful business categories.
- **Knowledge Access:** Finding relevant information inside company documents.
- **Decision Support:** Coordinating specialized agents to produce structured insights.

## 03 · Core Capabilities

| Module | Description |
|---|---|
| Retail Analytics | Sales, revenue, product and monthly performance analysis |
| Review Intelligence | Customer feedback classification into business categories |
| Knowledge Retrieval | Document ingestion, chunking and semantic retrieval |
| Source References | Displaying the documents and chunks supporting retrieved answers |
| Multi-Agent System | Specialized agents for analytics, classification, knowledge and recommendations |
| Decision Support | Structured business insights based on available information |

## 04 · Multi-Agent Architecture

The system is organized around five specialized agents.

| Agent | Responsibility |
|---|---|
| Manager Agent | Coordinates tasks and delegates requests |
| Data Analyst Agent | Analyzes retail data and business metrics |
| Classification Agent | Organizes customer reviews into categories |
| Knowledge Agent | Retrieves relevant information from the knowledge base |
| Recommendation Agent | Produces business recommendations from available insights |

### Agent Workflow

```mermaid
flowchart TD
    A["User Request"] --> B["Manager Agent"]
    B --> C["Task Analysis & Delegation"]
    C --> D["Data Analyst Agent"]
    C --> E["Classification Agent"]
    C --> F["Knowledge Agent"]
    D --> G["Recommendation Agent"]
    E --> G
    F --> G
    G --> H["Structured Business Insights"]
```

## 05 · Retail Analytics

The analytics module works with the supplied retail datasets.

**Key analysis areas:**

- Order data cleaning and duplicate handling.
- Product-level sales analysis.
- Monthly sales and revenue trends.
- Revenue calculations after discounts.
- Product performance comparisons.
- Customer review distribution.

**Revenue calculation:**

```python
net_revenue = (
    quantity * unit_price
) * (1 - discount_pct / 100)
```

The calculation uses the dataset's discount percentage and order quantities. Order-status handling should follow the dataset's business rules.

## 06 · Customer Review Classification

Customer reviews are organized into five business categories:

1. Delivery
2. Product Defect
3. Billing
4. Order Fulfillment
5. Positive Feedback

The classification module uses an explainable rule-based baseline. Unmatched reviews should be identified separately instead of being presented as confidently classified.

This makes the classification process easier to inspect and evaluate.

## 07 · Knowledge Base & RAG

RetailMind AI includes a document retrieval module based on the supplied company knowledge-base documents.

**Knowledge-base topics:**

- Return Policy
- Warranty Policy
- Delivery Policy
- Billing and Refund
- Order Fulfillment
- Product Catalog

### Retrieval Pipeline

```mermaid
flowchart LR
    A["Business Documents"] --> B["Text Extraction"]
    B --> C["Document Chunking"]
    C --> D["Embedding / Retrieval Index"]
    D --> E["Semantic Search"]
    E --> F["Relevant Context"]
    F --> G["Answer with Source References"]
```

The retrieval workflow is designed to return relevant document context and source references. Answers should indicate when the available documents do not contain sufficient information.

## 08 · Technology Stack

| Layer | Technologies |
|---|---|
| Programming | Python |
| Backend API | FastAPI |
| Data Processing | Pandas, NumPy |
| Data Visualization | Frontend charts |
| Frontend | React, Vite |
| Knowledge Retrieval | Embeddings, Vector Search |
| Vector Database | ChromaDB, where configured |
| Testing | Pytest |
| Version Control | Git, GitHub |
| CI | GitHub Actions |

## 09 · Project Structure

```text
RetailMind-AI/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   ├── services/
│   │   ├── agents/
│   │   ├── analytics/
│   │   └── knowledge_base/
│   │
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   └── App.jsx
│   │
│   ├── package.json
│   └── vite.config.js
│
├── data/
│   ├── orders.csv
│   ├── products.csv
│   └── reviews.csv
│
├── Knowledge_Base/
│   ├── Return_Policy.txt
│   ├── Warranty_Policy.txt
│   ├── Delivery_Policy.txt
│   ├── Billing_and_Refund.txt
│   ├── Order_Fulfillment.txt
│   └── Product_Catalog.txt
│
├── .github/
│   └── workflows/
│
├── docs/
├── README.md
└── .gitignore
```

*Note: This is the intended logical structure. Adjust folder and filename entries to match the actual repository.*

## 10 · Installation & Setup

### Prerequisites

- Python 3.10+
- Node.js and npm
- Git

### Clone Repository

```bash
git clone https://github.com/haniaeman2026-pixel/retail-ai-multi-agent-system.git

cd retail-ai-multi-agent-system
```

### Backend Setup

```powershell
cd backend

python -m venv .venv

.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

Create your environment file if required:

```powershell
Copy-Item .env.example .env
```

Start the backend:

```powershell
python -m uvicorn app.main:app --reload
```

Backend API:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

### Frontend Setup

Open another terminal:

```powershell
cd frontend

npm install

npm run dev
```

Frontend:

```text
http://localhost:5173
```

## 11 · API Reference

The planned API interface includes the following endpoints. Confirm each endpoint against the running backend before relying on it.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | API health check |
| GET | `/api/overview` | Retail analytics overview |
| GET | `/api/reviews` | Review classification results |
| GET | `/api/reviews/export` | Export classified reviews |
| GET | `/api/knowledge/sources` | Knowledge-base source information |
| POST | `/api/ask` | Ask a knowledge-base question |
| GET | `/api/agents` | Agent information |

## 12 · Testing

Run backend tests:

```powershell
cd backend

python -m pytest -q
```

Build the frontend:

```powershell
cd frontend

npm run build
```

These commands help verify backend tests and frontend production-build compatibility.

## 13 · Engineering Considerations

- Keep data-processing logic separate from API routes.
- Use environment variables for configuration and credentials.
- Keep source references attached to retrieved knowledge.
- Handle unmatched review text transparently.
- Validate input data before calculating business metrics.
- Test API endpoints and data-processing functions independently.

## 14 · Future Improvements

- Machine-learning-based review classification.
- LLM-powered answer generation with grounded citations.
- Advanced agent orchestration and execution traces.
- Interactive business reporting.
- Role-based access and audit logging.
- Production monitoring and deployment automation.

## 15 · Project Information

| Detail | Information |
|---|---|
| Project | RetailMind AI |
| Domain | Retail Intelligence |
| Category | AI & Data Science |
| Architecture | Multi-Agent Decision Support |
| Primary Language | Python |
| Interface | React + FastAPI |
| Repository | [GitHub Repository](https://github.com/haniaeman2026-pixel/retail-ai-multi-agent-system.git) |

---

<div align="center">

<img src="https://capsule-render.vercel.app/api?type=rect&height=2&color=0:2563EB,100:0F766E" width="100%" />

### Built with Python, Data Intelligence & AI Engineering

**Developed by Hania Eman**

<sub>RetailMind AI · Enterprise Retail Intelligence Platform</sub>

<img src="https://capsule-render.vercel.app/api?type=waving&height=110&section=footer&color=0:101827,50:172B4D,100:2563EB" width="100%" />

</div>
