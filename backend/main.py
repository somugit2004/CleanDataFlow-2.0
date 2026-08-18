import os
import time
import logging
import uvicorn
from collections import defaultdict
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from backend.config import settings
from backend.api.routes import api_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="CleanDataFlow 2.0 Institutional Market Anomaly & Risk Analysis Engine"
)

# 1. CORS Configuration (Permissive for local & production deployment cross-origin frontend access)
env_origins = os.getenv("ALLOWED_ORIGINS", "").split(",")
allowed_origins = [o.strip() for o in env_origins if o.strip()] or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins if allowed_origins != ["*"] else ["*"],
    allow_credentials=False if allowed_origins == ["*"] else True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# 2. In-Memory IP Rate Limiter Middleware
IP_REQUEST_LOGS = defaultdict(list)
EXPENSIVE_IP_LOGS = defaultdict(list)

def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"

@app.middleware("http")
async def rate_limiting_and_security_headers_middleware(request: Request, call_next):
    client_ip = get_client_ip(request)
    now = time.time()
    path = request.url.path

    # Clean old records (> 60 seconds)
    IP_REQUEST_LOGS[client_ip] = [t for t in IP_REQUEST_LOGS[client_ip] if now - t < 60]
    EXPENSIVE_IP_LOGS[client_ip] = [t for t in EXPENSIVE_IP_LOGS[client_ip] if now - t < 60]

    # Stricter limit for expensive endpoints (analysis, quotes)
    if path.startswith("/api/analysis") or path.startswith("/api/watchlist/quotes"):
        if len(EXPENSIVE_IP_LOGS[client_ip]) >= 60:  # Max 60 expensive requests per minute
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded for expensive endpoints. Please wait before retrying."}
            )
        EXPENSIVE_IP_LOGS[client_ip].append(now)

    # General API limit
    if path.startswith("/api/"):
        if len(IP_REQUEST_LOGS[client_ip]) >= 150:  # Max 150 general API requests per minute
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please wait before retrying."}
            )
        IP_REQUEST_LOGS[client_ip].append(now)

    response: Response = await call_next(request)

    # 3. Production Security Headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob: https:; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.tailwindcss.com https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.tailwindcss.com; "
        "font-src 'self' data: https://fonts.gstatic.com; "
        "img-src 'self' data: https:; "
        "connect-src 'self' https: http: ws: wss:;"
    )

    return response

# 4. Production Exception Handler (No Internal Leakage)
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled Exception on {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."}
    )

# Include Backend API Router
app.include_router(api_router)

# Explicit Page Routes serving root frontend files
@app.get("/", response_class=FileResponse)
def serve_home():
    return FileResponse(os.path.join(ROOT_DIR, "index.html"))

@app.get("/index.html", response_class=FileResponse)
def serve_index_html():
    return FileResponse(os.path.join(ROOT_DIR, "index.html"))

@app.get("/stocks.html", response_class=FileResponse)
def serve_stocks_html():
    return FileResponse(os.path.join(ROOT_DIR, "stocks.html"))

@app.get("/analysis.html", response_class=FileResponse)
def serve_analysis_html():
    return FileResponse(os.path.join(ROOT_DIR, "analysis.html"))

@app.get("/watchlist.html", response_class=FileResponse)
def serve_watchlist_html():
    return FileResponse(os.path.join(ROOT_DIR, "watchlist.html"))

@app.get("/indices.html", response_class=FileResponse)
def serve_indices_html():
    return FileResponse(os.path.join(ROOT_DIR, "indices.html"))

# 5. Strict Path Traversal Protection for Static Assets
ALLOWED_STATIC_EXTENSIONS = {".css", ".js", ".png", ".jpg", ".jpeg", ".svg", ".ico", ".json", ".txt", ".html", ".map"}
FORBIDDEN_KEYWORDS = {"backend", "storage", "database", ".env", ".db", ".py", ".key", ".pem", ".git"}

@app.get("/{filename}")
def serve_root_asset(filename: str):
    # Reject API prefix or empty filenames
    if not filename or filename.startswith("api"):
        raise HTTPException(status_code=404, detail="Not Found")

    # Reject path traversal characters & forbidden keywords
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid asset path parameter")

    clean_filename = os.path.basename(filename)
    ext = os.path.splitext(clean_filename)[1].lower()

    if ext not in ALLOWED_STATIC_EXTENSIONS:
        raise HTTPException(status_code=403, detail="Access forbidden for this file extension")

    for kw in FORBIDDEN_KEYWORDS:
        if kw in clean_filename.lower():
            raise HTTPException(status_code=403, detail="Access to internal file is forbidden")

    file_path = os.path.abspath(os.path.join(ROOT_DIR, clean_filename))
    
    # Ensure path stays strictly inside ROOT_DIR
    if not file_path.startswith(ROOT_DIR) or not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail=f"Asset {clean_filename} not found")

    return FileResponse(file_path)

if __name__ == "__main__":
    logger.info(f"Starting CleanDataFlow FastAPI Backend on {settings.HOST}:{settings.PORT}")
    uvicorn.run("backend.main:app", host=settings.HOST, port=settings.PORT, reload=True)
