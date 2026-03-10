from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from .core.firebase_init import initialize_firebase
from .core.auth import get_current_user
from .routers.ai import router as ai_router
from .routers.auth import router as auth_router
from .routers.complaints import router as complaints_router
from .routers.admin import router as admin_router
from .routers.department import router as department_router

# Initialize Firebase
initialize_firebase()

app = FastAPI(
    title="Gen AI Project API",
    description="API for the Gen AI Project backend with RBAC",
    version="2.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth_router)
app.include_router(ai_router)
app.include_router(complaints_router)
app.include_router(admin_router)
app.include_router(department_router)

@app.get("/")
def read_root():
    return {
        "message": "Gen AI Civic Assistant API with RBAC",
        "version": "2.0.0"
    }

@app.get("/secure-data")
def secure_data(user=Depends(get_current_user)):
    return {
        "message": "This is secure data",
        "user": user.get("email"),
        "role": user.get("role", "user")
    }