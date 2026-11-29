"""
Unified FastAPI + PyDataUI Track 1 Example.

Run with PyDataUI:
    python examples/fastapi_track1_unified.py

Run directly with Uvicorn (serves BOTH UI and FastAPI REST endpoints):
    uvicorn examples.fastapi_track1_unified:api --reload --port 8000

Or inspect in headless terminal mode (TUI):
    pydataui tui examples/fastapi_track1_unified.py --once
"""
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware
import pydataui as pdu


# 1. Configure PyDataUI (Track 1 procedural interface)
pdu.set_page_config(
    title="Unified FastAPI + PyDataUI Gateway",
    layout="wide",
    theme="zinc",
    dark_mode=True,
    swagger_ui_parameters={"filter": True, "persistAuthorization": True},
)

app = pdu.get_app()
api = pdu.get_fastapi()  # Actual fastapi.FastAPI instance underneath PyDataUI

# 2. Attach standard FastAPI / Starlette middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 3. Shared in-memory job state accessible from BOTH FastAPI routes and UI handlers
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


app.include_router(router)


# 5. Track 1 UI sharing the exact same process & memory
def trigger_local_test():
    selected_model = pdu.session_state.get("selected_model", "llama-3.3-70b")
    record_job(str(selected_model), 24)


with pdu.sidebar():
    pdu.header("Gateway Controls")
    pdu.theme_toggle()
    pdu.selectbox("Active Model", ["llama-3.3-70b", "qwen-2.5-72b", "deepseek-r1"], key="selected_model")
    pdu.slider("Temperature", 0.0, 1.5, 0.7, key="temperature")
    pdu.button("Enqueue Sample Job", on_click=trigger_local_test)

pdu.title("Unified FastAPI + PyDataUI Studio")
pdu.success("Single FastAPI ASGI server serving UI (/), REST API (/api/v1/*), and Swagger (/docs).")

c1, c2, c3 = pdu.columns(3)
with c1:
    pdu.metric("Total Jobs", lambda: str(len(JOB_HISTORY)), delta="Live")
with c2:
    pdu.metric("Backend Engine", "FastAPI + Uvicorn")
with c3:
    pdu.metric("OpenAPI Docs", "/docs")

pdu.subheader("Recent Inference Jobs")
pdu.table(lambda: list(reversed(JOB_HISTORY)))


if __name__ == "__main__":
    print("UI Dashboard:  http://127.0.0.1:8000/")
    print("FastAPI JSON:  http://127.0.0.1:8000/api/v1/health")
    print("Swagger Docs:  http://127.0.0.1:8000/docs")
    pdu.run(host="127.0.0.1", port=8000)
