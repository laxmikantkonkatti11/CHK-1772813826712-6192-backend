from fastapi import APIRouter, Depends, HTTPException, status
from typing import Optional
from ..core.database import (
    create_complaint,
    get_all_complaints,
    get_user_complaints,
    get_complaint_by_id,
    get_complaints_by_department,
    subscribe_to_complaint
)
from ..core.auth import get_current_user, require_user
from ..models.models import ComplaintCreate
from ..core.rbac import UserRole, ComplaintStatus

router = APIRouter(prefix="/complaints", tags=["Complaints"])

@router.post("", status_code=status.HTTP_201_CREATED)
def submit_complaint(complaint: ComplaintCreate, user=Depends(require_user)):
    """
    Submits a new verified complaint to Firestore.
    Status will be set to 'pending_approval' by default.
    Requires: User role
    """
    data = complaint.dict()
    # Attach user information from token
    data["user_email"] = user.get("email")
    data["user_uid"] = user.get("uid")
    
    return create_complaint(data)

@router.get("")
def list_complaints(user=Depends(get_current_user)):
    """
    List complaints based on user role:
    - User: Only their own complaints
    - Admin: All complaints
    - Department: Complaints assigned to their department
    """
    user_role = user.get("role", UserRole.USER.value)
    
    if user_role == UserRole.ADMIN.value:
        # Admin can see all complaints
        return get_all_complaints()
    elif user_role == UserRole.DEPARTMENT.value:
        # Department users see only their assigned complaints
        department = user.get("department")
        if not department:
            raise HTTPException(status_code=400, detail="Department not found in user claims")
        return get_complaints_by_department(department)
    else:
        # Regular users see only their own complaints
        user_uid = user.get("uid")
        return get_user_complaints(user_uid)

@router.get("/my-complaints")
def get_my_complaints(user=Depends(get_current_user)):
    """
    Get the current user's own complaints with full history.
    """
    user_uid = user.get("uid")
    return get_user_complaints(user_uid)

@router.get("/map")
def get_map_complaints(user=Depends(get_current_user)):
    """
    Get all active complaints for the map view.
    Excludes resolved complaints.
    Visible to all logged-in users.
    """
    all_complaints = get_all_complaints()
    # local import to avoid circular dependency if needed, 
    # but RBAC enums are usually fine.
    # Filter out resolved complaints
    active_complaints = [
        c for c in all_complaints 
        if c.get("status") != ComplaintStatus.RESOLVED.value
    ]
    return active_complaints

@router.get("/{complaint_id}")
def get_complaint(complaint_id: str, user=Depends(get_current_user)):
    """
    Get a single complaint by ID.
    Access control: Users can only see their own complaints unless admin/department.
    """
    complaint = get_complaint_by_id(complaint_id)
    
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    user_role = user.get("role", UserRole.USER.value)
    user_uid = user.get("uid")
    
    # Check access permissions
    if user_role == UserRole.ADMIN.value:
        # Admin can view all
        return complaint
    elif user_role == UserRole.DEPARTMENT.value:
        # Department can view if assigned to them
        if complaint.get("assigned_to_department") == user.get("department"):
            return complaint
        raise HTTPException(status_code=403, detail="Access denied")
    else:
        # Regular user can only view their own
        if complaint.get("user_uid") == user_uid:
            return complaint
        raise HTTPException(status_code=403, detail="Access denied")

@router.post("/{complaint_id}/subscribe", status_code=status.HTTP_200_OK)
def subscribe(complaint_id: str, user=Depends(get_current_user)):
    """
    Subscribe to updates for a specific complaint.
    """
    user_email = user.get("email")
    if not user_email:
        raise HTTPException(status_code=400, detail="User email not found in token")
        
    result = subscribe_to_complaint(complaint_id, user_email)
    
    if result:
        return {"message": "Successfully subscribed to complaint updates"}
    else:
        return {"message": "Already subscribed"}
