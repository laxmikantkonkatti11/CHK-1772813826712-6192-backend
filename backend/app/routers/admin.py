"""
Admin router for complaint approval and management.
Requires admin role for all endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from ..core.auth import require_admin, get_current_user
from ..core.database import (
    get_complaints_by_status,
    get_complaint_by_id,
    approve_complaint,
    reject_complaint,
    get_admin_stats,
    get_all_complaints
)
from ..core.rbac import ComplaintStatus, UserRole
from ..models.models import ApproveComplaintRequest, RejectComplaintRequest, AdminStats

router = APIRouter(prefix="/admin", tags=["Admin"])

@router.get("/complaints/pending")
def get_pending_complaints(user=Depends(require_admin)):
    """
    Get all complaints pending approval.
    Requires: Admin role
    """
    return get_complaints_by_status(ComplaintStatus.PENDING_APPROVAL)

@router.get("/complaints/all")
def get_all_complaints_admin(user=Depends(require_admin)):
    """
    Get all complaints (full admin view).
    Requires: Admin role
    """
    return get_all_complaints()

@router.get("/complaints/{complaint_id}")
def get_complaint_detail(complaint_id: str, user=Depends(require_admin)):
    """
    Get detailed information about a specific complaint.
    Requires: Admin role
    """
    complaint = get_complaint_by_id(complaint_id)
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    return complaint

@router.post("/complaints/{complaint_id}/approve")
def approve_complaint_endpoint(
    complaint_id: str,
    request: ApproveComplaintRequest,
    user=Depends(require_admin)
):
    """
    Approve a complaint and assign it to the appropriate department.
    Requires: Admin role
    """
    return approve_complaint(
        complaint_id=complaint_id,
        admin_uid=user.get("uid"),
        admin_email=user.get("email"),
        notes=request.notes
    )

@router.post("/complaints/{complaint_id}/reject")
def reject_complaint_endpoint(
    complaint_id: str,
    request: RejectComplaintRequest,
    user=Depends(require_admin)
):
    """
    Reject a complaint with a reason.
    Requires: Admin role
    """
    if not request.reason or len(request.reason.strip()) < 10:
        raise HTTPException(
            status_code=400,
            detail="Rejection reason must be at least 10 characters"
        )
    
    return reject_complaint(
        complaint_id=complaint_id,
        admin_uid=user.get("uid"),
        admin_email=user.get("email"),
        reason=request.reason
    )

@router.get("/stats", response_model=AdminStats)
def get_admin_statistics(user=Depends(require_admin)):
    """
    Get statistics for admin dashboard.
    Requires: Admin role
    """
    return get_admin_stats()

@router.get("/complaints/by-status/{status}")
def get_complaints_by_status_endpoint(
    status: ComplaintStatus,
    user=Depends(require_admin)
):
    """
    Get complaints filtered by status.
    Requires: Admin role
    """
    return get_complaints_by_status(status)
