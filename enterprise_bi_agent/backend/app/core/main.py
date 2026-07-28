from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.v1 import auth, datasets, analytics, dashboards, ai, ml
from app.database import engine, Base, SessionLocal
from app.models import models

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

@app.on_event("startup")
def on_startup():
    # Initialize Database Tables
    Base.metadata.create_all(bind=engine)

    # Seed default roles if they don't exist
    db = SessionLocal()
    try:
        default_roles = [
            ("Super Admin", "Full system access"),
            ("BI Executive", "Access to executive summaries, dashboards, and decision support"),
            ("Data Analyst", "Access to data management, ETL, and analytics building"),
            ("Manager", "Access to team dashboards and reports"),
            ("Employee", "Access to assigned dashboards"),
            ("Client", "External read-only access to specific dashboards"),
            ("Viewer", "Read-only access to public dashboards")
        ]
        for role_name, description in default_roles:
            existing_role = db.query(models.Role).filter(models.Role.name == role_name).first()
            if not existing_role:
                db.add(models.Role(name=role_name, description=description))
        db.commit()
    finally:
        db.close()

# Set up CORS
if settings.BACKEND_CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

import time
from fastapi import Request
from fastapi.responses import JSONResponse

# Simple in-memory rate limiting store (fallback)
rate_limit_store = {}

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    # Exclude Swagger docs from rate limiting to prevent UI freezes
    if request.url.path in ["/docs", "/redoc", "/openapi.json"]:
        return await call_next(request)
        
    client_ip = request.client.host if request.client else "unknown"
    current_time = time.time()
    
    window = 60  # seconds
    limit = 100  # max requests per window
    
    if client_ip not in rate_limit_store:
        rate_limit_store[client_ip] = []
        
    # Keep only timestamps within the current window
    timestamps = [t for t in rate_limit_store[client_ip] if current_time - t < window]
    rate_limit_store[client_ip] = timestamps
    
    if len(timestamps) >= limit:
        return JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded. Maximum 100 requests per minute."}
        )
        
    rate_limit_store[client_ip].append(current_time)
    response = await call_next(request)
    return response

# Include Routers
app.include_router(auth.router, prefix=f"{settings.API_V1_STR}/auth", tags=["Authentication"])
app.include_router(datasets.router, prefix=f"{settings.API_V1_STR}/datasets", tags=["Datasets"])
app.include_router(analytics.router, prefix=f"{settings.API_V1_STR}/analytics", tags=["Analytics"])
app.include_router(dashboards.router, prefix=f"{settings.API_V1_STR}/dashboards", tags=["Dashboards"])
app.include_router(ai.router, prefix=f"{settings.API_V1_STR}/ai", tags=["AI Chatbot"])
app.include_router(ml.router, prefix=f"{settings.API_V1_STR}/ml", tags=["Machine Learning"])

@app.get("/")
def root():
    return {
        "message": "Welcome to the Enterprise BI Executive Agent Platform API",
        "docs": "/docs"
    }
