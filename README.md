<div align="center">

# 🛡️ FraudShield AI

### An end-to-end financial fraud intelligence and transaction risk platform

Detect suspicious transactions · Score risk · Explain decisions · Uncover fraud networks · Support investigations

<br>

[![Live App](https://img.shields.io/badge/🚀_Live_App-Streamlit-FF4B4B?style=for-the-badge)](https://fraudshield-ai-ao2h5rzwo7pve4euwltznb.streamlit.app/)

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)
![LightGBM](https://img.shields.io/badge/LightGBM-02A676)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)
![Status](https://img.shields.io/badge/status-in_development-orange)

</div>

---

## 🚀 Live Demo

**👉 [Open the FraudShield AI dashboard](https://fraudshield-ai-ao2h5rzwo7pve4euwltznb.streamlit.app/)**

The dashboard is deployed on Streamlit Community Cloud and is updated as new modules are completed. See the [Development Status](#-development-status) section for what is currently implemented.

> ⏳ Free-tier Streamlit apps go to sleep after a period of inactivity. If you see a "wake up" screen, click the button and give it a few seconds to start.

---

## 📑 Table of Contents

- [Overview](#-overview)
- [Project Objectives](#-project-objectives)
- [Key Features](#-key-features)
- [Architecture](#-architecture)
- [Technology Stack](#-technology-stack)
- [Development Status](#-development-status)
- [Getting Started](#-getting-started)
- [API Reference](#-api-reference)
- [Testing](#-testing)
- [Data and Evaluation](#-data-and-evaluation)
- [Project Structure](#-project-structure)
- [Roadmap](#-roadmap)
- [Responsible Use](#-responsible-use)
- [Author](#-author)

---

## 🔍 Overview

FraudShield AI is a portfolio project that brings together **data science, machine learning, explainable AI and backend engineering** to simulate how a modern fraud-detection system supports analysts. It is designed to cover the full lifecycle: ingesting transactions, engineering features, training and evaluating models, serving risk scores through an API, explaining individual predictions, uncovering suspicious networks and monitoring the system over time.

The emphasis is on **realistic engineering practices**: containerised infrastructure, a typed API, automated tests, leakage-aware evaluation and cost-sensitive metrics, rather than a single notebook with a high accuracy score.

---

## 🎯 Project Objectives

- Detect potentially fraudulent financial transactions.
- Generate transaction-level risk scores.
- Explain predictions using Explainable AI.
- Identify suspicious transaction networks.
- Support fraud alert investigation workflows.
- Monitor data quality and model performance.

---

## ✨ Key Features

| Capability | Description |
|---|---|
| **Risk Scoring** | Transaction-level fraud probability produced by gradient-boosted models (LightGBM) |
| **Explainability** | SHAP-based global and per-transaction explanations so analysts can see *why* a transaction was flagged |
| **Network Analysis** | Graph analytics with NetworkX to surface connected accounts, shared devices and suspicious clusters |
| **Investigation Workflow** | Dashboard for reviewing, prioritising and triaging fraud alerts |
| **Monitoring** | Data-quality checks and model performance tracking over time |
| **Production-Style Backend** | FastAPI service backed by PostgreSQL and Redis, fully containerised with Docker Compose |

> Features are delivered incrementally. Check the [Development Status](#-development-status) for what is live today.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    A[Transaction Data] --> B[Ingestion & Validation]
    B --> C[(PostgreSQL)]
    C --> D[Feature Engineering]
    D --> E[Model Training<br/>LightGBM / Scikit-learn]
    E --> F[Model Registry]
    F --> G[FastAPI Scoring Service]
    G <--> H[(Redis Cache)]
    G --> I[SHAP Explanations]
    C --> J[Graph Analytics<br/>NetworkX]
    G --> K[Streamlit Dashboard]
    I --> K
    J --> K
    K --> L[Analyst Investigation]
    G --> M[Monitoring & Data Quality]
```

---

## 🧰 Technology Stack

| Layer | Technology |
|---|---|
| Programming | Python |
| API | FastAPI |
| Database | PostgreSQL |
| Caching | Redis |
| Data Processing | Pandas, NumPy |
| Machine Learning | Scikit-learn, LightGBM |
| Explainability | SHAP |
| Graph Analytics | NetworkX |
| Dashboard | Streamlit |
| Infrastructure | Docker, Docker Compose |
| Testing | Pytest |
| Version Control | Git, GitHub |

---

## 📊 Development Status

**Foundation**

- [x] Project structure
- [x] Docker development environment
- [x] PostgreSQL integration
- [x] Redis integration
- [x] FastAPI application
- [x] Health and readiness endpoints
- [x] Automated API tests

**Data and Modelling**

- [ ] Transaction data ingestion
- [ ] Data validation and feature engineering
- [ ] Fraud detection models
- [ ] Model explainability

**Analytics and Operations**

- [ ] Fraud network analysis
- [ ] Investigation dashboard
- [ ] Model monitoring
- [ ] CI/CD pipeline

---

## ⚡ Getting Started

### Prerequisites

- [Docker Engine](https://docs.docker.com/engine/install/)
- [Docker Compose](https://docs.docker.com/compose/install/)
- [Git](https://git-scm.com/downloads)

### Installation

**1. Clone the repository and enter the project directory**

```bash
git clone https://github.com/souravgupta166/<repository-name>.git
cd <repository-name>
```

**2. Create your environment file**

```bash
cp .env.example .env
```

Open `.env` and configure a **secure PostgreSQL password**. Never commit this file.

**3. Build and start the application**

```bash
docker compose up -d --build
```

**4. Check that the services are running**

```bash
docker compose ps
```

**5. Open the API documentation**

Interactive Swagger docs are available at: <http://localhost:8000/docs>

**6. Verify readiness**

```bash
curl http://localhost:8000/ready
```

### Stopping the stack

```bash
docker compose down
```

---

## 🔌 API Reference

Interactive documentation is generated automatically by FastAPI.

| Endpoint | Method | Purpose |
|---|---|---|
| `/docs` | GET | Interactive Swagger UI |
| `/health` | GET | Liveness check: is the API process running? |
| `/ready` | GET | Readiness check: are PostgreSQL and Redis reachable? |

More endpoints (transaction ingestion, scoring, explanations) will be added as the corresponding modules are completed.

---

## 🧪 Testing

Run the automated test suite inside the API container:

```bash
docker compose exec api pytest tests/ -v
```

---

## 📈 Data and Evaluation

The project will use **publicly available datasets with documented provenance and licensing**.

Fraud detection is a difficult evaluation problem, so model development explicitly accounts for:

| Concern | Approach |
|---|---|
| **Class imbalance** | Fraud is rare; accuracy is misleading, so imbalance-aware training and metrics are used |
| **Temporal validity** | Temporal train/test splits that mimic real deployment instead of random shuffling |
| **Data leakage** | Careful feature design and pipeline separation to prevent future information leaking into training |
| **Threshold-based metrics** | Precision and recall, F1-score |
| **Ranking quality** | PR-AUC, which is more informative than ROC-AUC on heavily imbalanced data |
| **Business impact** | Cost-sensitive evaluation that weighs missed fraud against false alarms |

---

## 🗂️ Project Structure

> The layout below is indicative. Adjust folder names to match your repository.

```text
fraudshield-ai/
├── app/                  # FastAPI application
│   ├── api/              # Routes (health, readiness, scoring, ...)
│   ├── core/             # Configuration and settings
│   ├── db/               # Database models and sessions
│   └── services/         # Business logic
├── dashboard/            # Streamlit investigation dashboard
├── ml/                   # Training, features, evaluation
├── tests/                # Pytest suite
├── docker-compose.yml
├── Dockerfile
├── .env.example
└── README.md
```

---

## 🗺️ Roadmap

1. **Ingestion & validation**: load public transaction data into PostgreSQL with schema and quality checks.
2. **Feature engineering**: time-aware, leakage-safe features.
3. **Modelling**: baseline (logistic regression) followed by LightGBM with imbalance handling.
4. **Explainability**: SHAP summaries and per-transaction reason codes.
5. **Network analysis**: graph construction and suspicious-cluster detection.
6. **Investigation dashboard**: alert queue, case view and analyst feedback.
7. **Monitoring**: drift, data quality and performance tracking.
8. **CI/CD**: automated testing and build pipeline with GitHub Actions.

---

## ⚖️ Responsible Use

FraudShield AI is an **educational and portfolio project**. It is **not connected to a real financial institution** and is **not intended for production financial decision-making**. Model outputs should never be used to make real decisions about real people.

---

## 👤 Author

**Sourav Gupta**

[![GitHub](https://img.shields.io/badge/GitHub-souravgupta166-181717?logo=github)](https://github.com/souravgupta166)
[![Live App](https://img.shields.io/badge/Live_App-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://fraudshield-ai-ao2h5rzwo7pve4euwltznb.streamlit.app/)

---

<div align="center">

If you find this project interesting, consider giving it a ⭐

</div>
