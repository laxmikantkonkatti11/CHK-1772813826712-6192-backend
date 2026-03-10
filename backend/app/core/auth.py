import os
import json
import firebase_admin
from firebase_admin import credentials, auth
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
from .rbac import UserRole, Department, get_user_role_from_token, verify_role_access

from dotenv import load_dotenv
from pathlib import Path

# Load environment variables from backend root
env_path = Path(__file__).parents[2] / ".env"
load_dotenv(dotenv_path=env_path, override=True)

# Path to the service account key file
CREDENTIALS_FILE = str(Path(__file__).parents[2] / "firebase_credentials.json")

security = HTTPBearer()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """
    Verify Firebase token and return user information with role.
    """
    token = credentials.credentials
    try:
        if not firebase_admin._apps:
             raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Firebase not initialized"
            )

        # Verify with 60 seconds of leeway for clock skew
        decoded_token = auth.verify_id_token(token, clock_skew_seconds=60)
        
        # Extract role and department from custom claims
        role, department = get_user_role_from_token(decoded_token)
        
        # Add role info to the decoded token
        decoded_token["role"] = role.value
        if department:
            decoded_token["department"] = department.value
            
        return decoded_token
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid authentication credentials: {e}",
            headers={"WWW-Authenticate": "Bearer"},
        )

class RoleChecker:
    """
    Dependency class to check if user has required role.
    Usage: Depends(RoleChecker(UserRole.ADMIN))
    """
    def __init__(self, allowed_roles: list[UserRole]):
        self.allowed_roles = allowed_roles
    
    def __call__(self, user=Depends(get_current_user)):
        user_role_str = user.get("role", UserRole.USER.value)
        try:
            user_role = UserRole(user_role_str)
        except ValueError:
            user_role = UserRole.USER
        
        if user_role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access forbidden. Required role: {[r.value for r in self.allowed_roles]}"
            )
        return user

def require_admin(user=Depends(get_current_user)):
    """Dependency to require admin role"""
    if user.get("role") != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return user

def require_department(user=Depends(get_current_user)):
    """Dependency to require department role"""
    if user.get("role") != UserRole.DEPARTMENT.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Department access required"
        )
    return user

def require_user(user=Depends(get_current_user)):
    """Dependency to require user role (citizen)"""
    if user.get("role") not in [UserRole.USER.value, UserRole.ADMIN.value]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User access required"
        )
    return user
