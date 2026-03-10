"""
Pydantic models and schemas for the API.
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime
from ..core.rbac import UserRole, Department, ComplaintStatus

# ============ USER MODELS ============

class UserRegister(BaseModel):
    email: EmailStr
    password: str
    role: Optional[UserRole] = UserRole.USER
    department: Optional[Department] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

# ============ COMPLAINT MODELS ============

class ComplaintCreate(BaseModel):
    """Schema for creating a new complaint"""
    issue: str
    severity: str
    location: str
    department: str
    urgency_score: float = Field(ge=0.0, le=1.0)
    summary: str
    description: str
    latitude: float
    longitude: float
    image_url: str  # Required - image is mandatory for complaints

class ActivityLogEntry(BaseModel):
    """Schema for activity log entries"""
    timestamp: str
    action: str
    by_uid: str
    by_email: str
    notes: Optional[str] = None

class ComplaintResponse(BaseModel):
    """Schema for complaint response"""
    id: str
    user_uid: str
    user_email: str
    issue: str
    severity: str
    location: str
    department: str
    urgency_score: float
    summary: str
    description: str
    latitude: float
    longitude: float
    image_url: Optional[str] = None
    status: ComplaintStatus
    assigned_to_department: Optional[str] = None
    assigned_at: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    rejected_by: Optional[str] = None
    rejection_reason: Optional[str] = None
    resolved_by: Optional[str] = None
    resolved_at: Optional[str] = None
    resolution_notes: Optional[str] = None
    activity_log: List[ActivityLogEntry] = []
    subscribers: List[str] = []
    is_duplicate: Optional[bool] = False
    timestamp: str

# ============ ADMIN MODELS ============

class ApproveComplaintRequest(BaseModel):
    """Schema for approving a complaint"""
    notes: Optional[str] = None

class RejectComplaintRequest(BaseModel):
    """Schema for rejecting a complaint"""
    reason: str

# ============ DEPARTMENT MODELS ============

class StartWorkRequest(BaseModel):
    """Schema for starting work on a complaint"""
    notes: Optional[str] = None

class ResolveComplaintRequest(BaseModel):
    """Schema for resolving a complaint"""
    resolution_notes: str

class AddCommentRequest(BaseModel):
    """Schema for adding a comment to a complaint"""
    comment: str

# ============ STATISTICS MODELS ============

class AdminStats(BaseModel):
    """Statistics for admin dashboard"""
    total_complaints: int
    pending_approval: int
    approved: int
    rejected: int
    in_progress: int
    resolved: int

class DepartmentStats(BaseModel):
    """Statistics for department dashboard"""
    assigned_complaints: int
    in_progress: int
    resolved: int
    department_name: str
