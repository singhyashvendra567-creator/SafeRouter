from fastapi import FastAPI
from pydantic import BaseModel
from guard import inspect_prompt
from router import route_query

app = FastAPI(title="SafeRouter API Gateway", version="2.0")


class RouteRequest(BaseModel):
    prompt: str
    simulate_offline: bool = False
    budget_exceeded: bool = False


@app.get("/health")
def health():
    return {"status": "online", "service": "SafeRouter Hybrid AI Gateway"}


@app.post("/v1/route")
def route_endpoint(req: RouteRequest):
    guard_res = inspect_prompt(req.prompt)
    if not guard_res["allowed"]:
        return {
            "status": "BLOCKED",
            "reasons": guard_res["reasons"],
            "reply": None,
            "cost_usd": 0.0,
        }
    res = route_query(
        guard_res["sanitized_prompt"],
        has_pii=guard_res["has_pii"],
        simulate_offline=req.simulate_offline,
        budget_exceeded=req.budget_exceeded,
    )
    return {
        "status": guard_res["action"],
        "guard_notes": guard_res["reasons"],
        **res,
    }