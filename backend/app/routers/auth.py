from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel, EmailStr
import firebase_admin
from firebase_admin import auth
import requests
import os
from dotenv import load_dotenv

from ..core.firebase_init import initialize_firebase
from ..core.auth import get_current_user

load_dotenv()

router = APIRouter(prefix="/auth", tags=["Authentication"])

# --- Models ---
class UserRegister(BaseModel):
    email: EmailStr
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

# --- Configuration ---
# You need to get this from your Firebase Project Settings > General > Web API Key
FIREBASE_WEB_API_KEY = os.getenv("FIREBASE_WEB_API_KEY")

# --- Endpoints ---

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(user: UserRegister):
    """
    Register a new user using Firebase Admin SDK.
    """
    try:
        # Ensure Firebase is initialized
        if not firebase_admin._apps:
            initialize_firebase()
        
        # Create user in Firebase Authentication
        new_user = auth.create_user(
            email=user.email,
            password=user.password
        )

        # Set default role for new users
        from ..core.rbac import set_user_role, UserRole
        set_user_role(new_user.uid, UserRole.ADMIN)

        return {"message": "User registered successfully", "uid": new_user.uid}
    except auth.EmailAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already exists"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error registering user: {str(e)}"
        )

@router.post("/login")
def login(user: UserLogin):
    """
    Login a user using Firebase REST API (Identity Toolkit).
    Returns the ID Token (access token) and Refresh Token.
    """
    if not FIREBASE_WEB_API_KEY or FIREBASE_WEB_API_KEY == "YOUR_WEB_API_KEY_HERE":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server misconfiguration: FIREBASE_WEB_API_KEY not set."
        )

    url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={FIREBASE_WEB_API_KEY}"
    payload = {
        "email": user.email,
        "password": user.password,
        "returnSecureToken": True
    }

    response = requests.post(url, json=payload)
    
    if response.status_code == 200:
        data = response.json()
        return {
            "access_token": data["idToken"],
            "refresh_token": data["refreshToken"],
            "expires_in": data["expiresIn"],
            "localId": data["localId"]
        }
    else:
        try:
            error_details = response.json().get("error", {}).get("message", "Unknown error")
        except:
            error_details = response.text
            
        if "INVALID_PASSWORD" in error_details or "EMAIL_NOT_FOUND" in error_details:
             raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password"
            )
        
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Login failed: {error_details}"
        )

@router.get("/me")
def get_current_user_info(current_user=Depends(get_current_user)):
    """
    Get current user information including role and department.
    """
    return {
        "uid": current_user["uid"],
        "email": current_user["email"],
        "role": current_user.get("role", "user"),
        "department": current_user.get("department")
    }
