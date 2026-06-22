# Operations Copilot 🚀

Operations Copilot is an AI-powered email triage and task automation system. It bridges the gap between inbound communications (emails), internal knowledge bases (Notion), and backend services to streamline operations. The system is built on a hybrid architecture combining a high-performance **FastAPI** backend microservice (powered by **NVIDIA NIM Llama 3.1**) and an **n8n** automation workflow.

---

## 📸 Workflow Architecture

The automated operations pipeline is represented by the following n8n workflow diagram:

![n8n Workflow](assets/n8n_workflow.png)

---

## ⚡ Features & Workflows

The copilot implements two primary operations flows:

### 1. Real-Time Gmail Triage & Routing (Gmail Trigger)
* **Ingestion:** Listens for inbound emails via Gmail.
* **Information Extraction:** Extracts key details (sender, subject, email body) from the email using an LLM.
* **Intelligent Classification & Triage:** Calls the FastAPI microservice to:
  * Classify email intent (`sales_demo`, `bug_report`, `partnership`, `job_application`, `support_request`, `other`).
  * Determine operational urgency (`high`, `medium`, `low`).
  * Semantically match the inquiry against your team's knowledge base (pulled from **Notion**).
* **Automated Reply & Logging:** 
  * Automatically creates a draft reply in Gmail using the matched resolution.
  * Appends a record to a **Google Sheet** dashboard for tracking.

### 2. Sheet-Driven Scheduled Operations (Schedule Trigger)
* **Triggers:** Periodically retrieves outstanding customer/operational rows from Google Sheets.
* **Aggregation:** Aggregates and structures the row data.
* **LLM Reasoning:** Uses the LLM chain to draft bulk replies/resolutions.
* **Notification:** Automatically emails the updates to clients and broadcasts notifications to a **Telegram** channel.

---

## 📁 Repository Structure

```directory
operations-copilot/
├── app/
│   ├── __init__.py
│   ├── agent.py          # LLM Orchestration & Prompting (NVIDIA NIM client)
│   ├── config.py         # Settings & environment validation (Pydantic v2)
│   ├── main.py           # FastAPI routes & error handling
│   └── schemas.py        # Request/Response validation models (Pydantic v2)
├── assets/
│   └── n8n_workflow.png  # n8n Workflow screenshot
├── .gitignore            # Keeps environment credentials safe
├── requirements.txt      # Python dependencies
├── test_connections.py   # Connection verification utility
├── workflow.json         # Exported n8n workflow schema
└── README.md             # Project documentation
```

---

## 🛠️ FastAPI Backend Installation & Run

### Prerequisites
* Python 3.10+
* NVIDIA NIM API Key
* Supabase (for database/logging storage, if enabled)

### 1. Set Up Environment Variables
Create a `.env` file in the root directory (do not commit this file to Git):
```env
NVIDIA_API_KEY=your_nvidia_api_key
NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1
NVIDIA_MODEL_NAME=meta/llama-3.1-70b-instruct
SUPABASE_URL=your_supabase_url
SUPABASE_SERVICE_ROLE_KEY=your_supabase_service_role_key
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Run Connection Tests
Verify that your credentials and integrations are configured correctly:
```bash
python test_connections.py
```

### 4. Run the Dev Server
```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
The server will start at `http://127.0.0.1:8000`. You can access the interactive API docs at `http://127.0.0.1:8000/docs`.

---

## 🔌 API Endpoints

### `POST /api/v1/triage`
Triages an email and matches it semantically against knowledge base records.

#### Request Body
```json
{
  "email_body": "Hi, I have a bug to report where my page fails to load.",
  "notion_docs": [
    {
      "property_issue": "Page load error",
      "property_solution": "Clear browser cache and reload."
    }
  ]
}
```

#### Response Body
```json
{
  "intent": "bug_report",
  "priority": "high",
  "summary": "User reports page load failure.",
  "next_action": "Investigate frontend console logs.",
  "confidence_score": 0.95,
  "matched_issue": "Page load error",
  "matched_solution": "Clear browser cache and reload."
}
```

### `GET /healthz`
Heartbeat check for liveness probes.

---

## 🛡️ Security Best Practices

1. **Never Commit `.env`:** The `.gitignore` is pre-configured to ignore `.env` files. Ensure you never use `git add -f` to force commit it.
2. **n8n Credential Masking:** When importing/exporting `workflow.json`, ensure that no direct tokens or user passwords are written within the nodes' raw parameters. Always rely on n8n's credential manager references.
3. **API Rate Limiting:** The backend is built to run on trusted local/internal networks. If exposing the FastAPI endpoint to the web, implement CORS filters and authentication tokens.
