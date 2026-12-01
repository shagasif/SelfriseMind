# SelfriseMind

**Tagline:** *Rise Into Your Potential.*  
An AI-powered personalized learning and examination platform (currently in **Phase 1: Local $0 Prototype Setup**).

---

## Repository Structure

```text
SelfriseMind/
├── frontend/          # Next.js + TypeScript + Tailwind CSS web app
├── backend/           # Python + FastAPI backend API
├── docs/              # Approved technical planning documents
├── .agents/           # Project rules and reusable AI skills
├── AGENTS.md          # Always-on project guidelines
├── PRD.md             # Product Requirements Document (unchanged)
├── SAD.md             # System Architecture Document (unchanged)
└── README.md          # This file
```

---

## Prerequisites (Free & Open Source)

- **Node.js** 20+ (includes `npm`)
- **Python** 3.11+ (on Windows, `py` launcher is supported)

---

## 1. Run the Backend (FastAPI)

Open a terminal in the project root:

```powershell
cd backend
```

Create and activate a virtual environment (first time only):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy the example environment file (optional for Phase 1, defaults work locally):

```powershell
Copy-Item .env.example .env
```

Start the FastAPI server:

```powershell
uvicorn app.main:app --reload --port 8000
```

- API root: `http://localhost:8000/`
- Health check: `http://localhost:8000/health`
- Interactive API docs (Swagger): `http://localhost:8000/docs`

---

## 2. Run the Frontend (Next.js)

Open a **second** terminal in the project root:

```powershell
cd frontend
npm install
Copy-Item .env.local.example .env.local
npm run dev
```

Open `http://localhost:3000` in your browser. You should see the **SelfriseMind** Phase 1 page showing **Backend API Connection: Connected: OK**.

---

## 3. Run Checks & Tests

### Backend
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\ruff.exe check .
```

### Frontend
```powershell
cd frontend
npm run lint
npm run build
```
