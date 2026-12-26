"""
Unified FastAPI + PyDataUI Declarative Example.

Run with PyDataUI:
    python examples/fastapi_unified_example.py

Run directly with Uvicorn (serves BOTH UI and FastAPI REST endpoints):
    uvicorn examples.fastapi_unified_example:api --reload --port 8000

Inspect in headless terminal mode (TUI):
    pydataui tui examples/fastapi_unified_example.py --once
"""
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

from pydataui import App, state
from pydataui.components import (
    Alert,
    Button,
    Card,
    Container,
    DataTable,
    Grid,
    Heading,
    MetricCard,
    Select,
    Slider,
    Text,
)

# 1. Configure the declarative PyDataUI application
app = App(
    title="Unified FastAPI + PyDataUI Gateway",
    theme="zinc",
    swagger_ui_parameters={"filter": True, "persistAuthorization": True},
)
api = app.fastapi  # The underlying fastapi.FastAPI instance

# 2. Attach standard FastAPI / Starlette middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 3. Shared in-memory job data accessible from BOTH FastAPI routes and UI actions
JOB_HISTORY = [
    {"id": "job-101", "model": "llama-3.3-70b", "status": "completed", "latency_ms": 14.2},
    {"id": "job-102", "model": "qwen-2.5-72b", "status": "completed", "latency_ms": 11.8},
]


class InferRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    model: str = "llama-3.3-70b"


def verify_token(x_service_token: str = Header(default="dev-secret")) -> str:
    if x_service_token != "dev-secret":
        raise HTTPException(status_code=401, detail="Invalid X-Service-Token header")
    return x_service_token


def record_job(model: str, prompt_len: int) -> None:
    JOB_HISTORY.append({
        "id": f"job-{100 + len(JOB_HISTORY) + 1}",
        "model": model,
        "status": "completed",
        "latency_ms": round(8.0 + (prompt_len % 15), 1),
    })


# 4. Standard FastAPI APIRouter (Pydantic + Depends + BackgroundTasks)
router = APIRouter(prefix="/api/v1", tags=["Unified Gateway"])


@router.get("/health")
async def health():
    return {"status": "healthy", "jobs_processed": len(JOB_HISTORY)}


@router.get("/jobs")
async def list_jobs():
    return {"jobs": JOB_HISTORY}


@router.post("/infer", dependencies=[Depends(verify_token)])
async def run_inference(payload: InferRequest, bg: BackgroundTasks):
    bg.add_task(record_job, payload.model, len(payload.prompt))
    return {
        "accepted": True,
        "model": payload.model,
        "preview": payload.prompt[:48],
    }


api.include_router(router)


# 5. Declarative UI state sharing the exact same process and memory
s = state(
    selected_model="llama-3.3-70b",
    temperature=0.7,
    jobs=list(JOB_HISTORY),
    total_jobs=len(JOB_HISTORY),
)


@s.action
def enqueue_sample_job():
    record_job(str(s.selected_model), 24)
    s.jobs = list(JOB_HISTORY)
    s.total_jobs = len(JOB_HISTORY)


@app.page("/", title="Unified FastAPI + PyDataUI Studio")
def home():
    return Container(
        Heading("Unified FastAPI + PyDataUI Studio", level=1),
        Alert(
            "Single FastAPI ASGI server serving UI (/), REST API (/api/v1/*), and Swagger (/docs).",
            variant="success",
        ),
        Grid(
            MetricCard("Total Jobs", s.total_jobs, delta="Live"),
            MetricCard("Backend Engine", "FastAPI + Uvicorn"),
            MetricCard("OpenAPI Docs", "/docs"),
            columns=3,
            class_name="my-6",
        ),
        Card(
            Heading("Gateway Controls", level=2),
            Select(
                label="Active Model",
                options=["llama-3.3-70b", "qwen-2.5-72b", "deepseek-r1"],
                bind=s.selected_model,
            ),
            Slider(
                label="Temperature",
                min=0.0,
                max=1.5,
                step=0.1,
                bind=s.temperature,
            ),
            Button("Enqueue Sample Job", on_click=enqueue_sample_job, variant="primary"),
            class_name="p-6 my-6 space-y-4",
        ),
        Heading("Recent Inference Jobs", level=2),
        DataTable(data=s.jobs, paginated=False),
        Text("Tip: inspect the live API contract at /docs.", class_name="text-sm text-muted-foreground mt-4"),
        class_name="max-w-5xl mx-auto py-8 px-4 space-y-4",
    )


if __name__ == "__main__":
    print("UI Dashboard:  http://127.0.0.1:8000/")
    print("FastAPI JSON:  http://127.0.0.1:8000/api/v1/health")
    print("Swagger Docs:  http://127.0.0.1:8000/docs")
    app.run(host="127.0.0.1", port=8000)
