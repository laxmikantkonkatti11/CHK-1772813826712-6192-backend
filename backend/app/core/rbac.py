"""
Role-Based Access Control (RBAC) utilities and constants.
Defines roles, departments, and helper functions for role management.
"""

from enum import Enum
from typing import Optional
import firebase_admin
from firebase_admin import auth
from fastapi import HTTPException, status
from .auth import initialize_firebase

# ============ ROLE & DEPARTMENT CONSTANTS ============

class UserRole(str, Enum):
    """User role types"""
    USER = "user"
    ADMIN = "admin"
    DEPARTMENT = "department"

class Department(str, Enum):
    """Supported departments"""
    GENERAL = "general"
    ROAD = "road"
    SANITATION = "sanitation"
    WATER_SUPPLY = "water_supply"
    ELECTRICITY = "electricity"
    TRAFFIC = "traffic"

class ComplaintStatus(str, Enum):
    """Complaint status types"""
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"

# ============ HELPER FUNCTIONS ============

def set_user_role(uid: str, role: UserRole, department: Optional[Department] = None):
    """
    Set custom claims for a user in Firebase Auth.
    
    Args:
        uid: Firebase user ID
        role: User role (user, admin, or department)
        department: Department name (required if role is DEPARTMENT)
    """
    try:
        # Ensure Firebase is initialized
        if not firebase_admin._apps:
            initialize_firebase()
        
        claims = {"role": role.value}
        
        if role == UserRole.DEPARTMENT:
            if not department:
                raise ValueError("Department must be specified for department role")
            claims["department"] = department.value
        
        auth.set_custom_user_claims(uid, claims)
        print(f"Successfully set role '{role.value}' for user {uid}")
        return True
    except Exception as e:
        print(f"Error setting user role: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to set user role: {str(e)}"
        )

def get_user_role_from_token(decoded_token: dict) -> tuple[UserRole, Optional[Department]]:
    """
    Extract role and department from decoded Firebase token.
    
    Args:
        decoded_token: Decoded Firebase ID token
        
    Returns:
        Tuple of (role, department)
    """
    role_str = decoded_token.get("role", UserRole.USER.value)
    department_str = decoded_token.get("department", None)
    
    try:
        role = UserRole(role_str)
    except ValueError:
        # Default to USER if invalid role
        role = UserRole.USER
    
    department = None
    if department_str:
        try:
            department = Department(department_str)
        except ValueError:
            pass
    
    return role, department

def verify_role_access(required_role: UserRole, user_role: UserRole) -> bool:
    """
    Verify if user has required role access.
    
    Args:
        required_role: The required role for the operation
        user_role: The user's actual role
        
    Returns:
        True if access is granted
    """
    # Admin has access to everything
    if user_role == UserRole.ADMIN:
        return True
    
    # Otherwise, exact role match required
    return user_role == required_role

def get_department_display_name(department: Department) -> str:
    """Get human-readable department name"""
    department_names = {
        Department.GENERAL: "General Department",
        Department.ROAD: "Road Department",
        Department.SANITATION: "Sanitation Department",
        Department.WATER_SUPPLY: "Water Supply Department",
        Department.ELECTRICITY: "Electricity Department",
        Department.TRAFFIC: "Traffic Department",
    }
    return department_names.get(department, department.value)
