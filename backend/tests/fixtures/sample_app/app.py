"""Sample micro-service application for FlagAtlas generic scanner testing."""

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse

app = FastAPI(title="SampleApp")


def is_feature_enabled(flag_name: str, user_id: str | None = None) -> bool:
    return True


def get_feature_value(flag_name: str, user_id: str | None = None, default: str = "") -> str:
    return default


@app.post("/api/v1/billing")
def process_billing(request: Request) -> Response:
    if is_feature_enabled("billing_killswitch"):
        return JSONResponse({"error": "Billing service disabled"}, status_code=503)
    return JSONResponse({"status": "processed"})


@app.get("/dashboard", response_class=HTMLResponse)
def get_dashboard(request: Request) -> HTMLResponse:
    metrics_active = is_feature_enabled("metrics_dashboard_v2")
    refresh_rate = get_feature_value("dashboard_refresh_rate", default="30s")
    context = {
        "feature_metrics": metrics_active,
        "rate": refresh_rate,
    }
    return HTMLResponse("<html>Rendered dashboard.html</html>")


@app.get("/public/info")
def get_public_info(request: Request) -> dict:
    debug_theme = is_feature_enabled("beta_tester_mode")
    return {"info": "public", "theme": debug_theme}
