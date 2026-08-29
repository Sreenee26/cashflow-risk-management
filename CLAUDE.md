# Cashflow Risk Management — Multi-Agent System

A fullstack web application powered by CrewAI multi-agent system for comprehensive cashflow risk management: cashflow forecasting, anomaly detection, scenario simulation, and a unified risk dashboard.

## Architecture

- **Backend**: FastAPI (Python) on port 8000
- **Frontend**: React + Vite + Recharts (proxies `/api` to backend)
- **Multi-agent**: CrewAI with `deepseek-v4-pro` via class proxy
- **Database**: SQLite via SQLAlchemy

## Running the app

```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn main:app --port 8000 --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Only the frontend port needs to be exposed. The Vite dev server proxies `/api` to the backend.

## Project structure

```
backend/
├── main.py              # FastAPI app, routes, startup
├── agents/              # CrewAI agent definitions
├── crews/               # CrewAI crew definitions
├── tools/               # Custom CrewAI tools (BaseTool subclasses)
├── models/schemas.py    # Pydantic models
├── database/db.py       # SQLAlchemy setup, models, CRUD
└── requirements.txt
frontend/
├── vite.config.js       # Proxies /api → backend
├── package.json
└── src/
    ├── main.jsx
    ├── App.jsx
    ├── api.js           # Fetch wrapper
    └── components/      # React components
```

## LLM Configuration

Uses the class proxy. Read the key from the environment — never hardcode it.