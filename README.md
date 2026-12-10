# Freelancing Project Management System (FPMS)

A strict **4-Tier Layered Architecture** Python application with both a **Streamlit Web Dashboard** (`app.py`) and a **FastAPI REST API** (`api.py`).

## 4-Tier Architecture
- **Layer 1A (`app.py`)**: Streamlit Web UI (no SQL or direct payment logic)
- **Layer 1B (`api.py`)**: FastAPI REST API under `/api/v1/` + Swagger Docs (`/docs`)
- **Layer 2 (`fpms/services/fpms_service.py`)**: `FPMSService` RBAC orchestrator & workflow logic
- **Layer 3 (`fpms/data/repositories.py`)**: SQLite repositories (`UserRepository`, `ProjectRepository`, `ProposalRepository`, `MilestoneRepository`, `NotificationRepository`)
- **Layer 4 (`fpms/data/database.py`)**: SQLite schema (`PRAGMA foreign_keys = ON`) & seed data (`fpms.db`)

## GoF Design Patterns (`fpms/patterns/`)
- **Factory Method (`factory.py`)**: `UserFactory.create_user(user_id, name, email, role, skills)` returning `Client`, `Freelancer`, or `Admin`
- **Adapter (`adapter.py`)**: `PaymentProcessor` with `StripePaymentAdapter` (USD -> integer cents for `StripeAPI.charge_card`) and `JazzCashPaymentAdapter` (USD -> PKR @ `278.50` for `JazzCashAPI.send_pkr_transfer`)
- **Observer (`observer.py`)**: `Observer`, `ProjectEventManager`, and `DatabaseNotificationObserver`

## Setup & Run
```bash
cd fpms-project
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Run Streamlit UI
```bash
streamlit run app.py
```

### Run FastAPI Server
```bash
uvicorn api:app --reload --port 8000
```
Swagger docs: `http://localhost:8000/docs`
