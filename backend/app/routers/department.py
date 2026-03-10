"""
Department router for managing assigned complaints.
Requires department role for all endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from ..core.auth import require_department, get_current_user
from ..core.database import (
    get_complaints_by_department,
    get_complaint_by_id,
    start_work_on_complaint,
    resolve_complaint,
    add_comment_to_complaint,
    get_department_stats,
    get_all_complaints_by_department,
    get_complaints_by_department_and_status
)
from ..core.rbac import ComplaintStatus, Department
from ..models.models import StartWorkRequest, ResolveComplaintRequest, AddCommentRequest, DepartmentStats

router = APIRouter(prefix="/department", tags=["Department"])

@router.get("/complaints")
def get_department_complaints(user=Depends(require_department)):
    """
    Get all complaints assigned to this department (includes assigned, in_progress, and resolved).
    Requires: Department role
    """
    department = user.get("department")
    if not department:
        raise HTTPException(
            status_code=400,
            detail="Department not found in user claims"
        )
    
    # Get all complaints for the department (not filtered by status)
    return get_all_complaints_by_department(department)

@router.get("/complaints/assigned")
def get_assigned_complaints(user=Depends(require_department)):
    """
    Get only assigned complaints (status = assigned) for this department.
    Requires: Department role
    """
    department = user.get("department")
    if not department:
        raise HTTPException(
            status_code=400,
            detail="Department not found in user claims"
        )
    
    return get_complaints_by_department_and_status(department, ComplaintStatus.ASSIGNED)

@router.get("/complaints/in-progress")
def get_in_progress_complaints(user=Depends(require_department)):
    """
    Get only in-progress complaints (status = in_progress) for this department.
    Requires: Department role
    """
    department = user.get("department")
    if not department:
        raise HTTPException(
            status_code=400,
            detail="Department not found in user claims"
        )
    
    return get_complaints_by_department_and_status(department, ComplaintStatus.IN_PROGRESS)

@router.get("/complaints/{complaint_id}")
def get_complaint_detail(complaint_id: str, user=Depends(require_department)):
    """
    Get detailed information about a specific complaint.
    Verifies the complaint is assigned to this department.
    Requires: Department role
    """
    department = user.get("department")
    complaint = get_complaint_by_id(complaint_id)
    
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    # Verify the complaint is assigned to this department
    if complaint.get("assigned_to_department") != department:
        raise HTTPException(
            status_code=403,
            detail="This complaint is not assigned to your department"
        )
    
    return complaint

@router.post("/complaints/{complaint_id}/start")
def start_work(
    complaint_id: str,
    request: StartWorkRequest,
    user=Depends(require_department)
):
    """
    Mark a complaint as in progress.
    Requires: Department role
    """
    department = user.get("department")
    complaint = get_complaint_by_id(complaint_id)
    
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    # Verify the complaint is assigned to this department
    if complaint.get("assigned_to_department") != department:
        raise HTTPException(
            status_code=403,
            detail="This complaint is not assigned to your department"
        )
    
    return start_work_on_complaint(
        complaint_id=complaint_id,
        dept_uid=user.get("uid"),
        dept_email=user.get("email"),
        notes=request.notes
    )

@router.post("/complaints/{complaint_id}/resolve")
def resolve_complaint_endpoint(
    complaint_id: str,
    request: ResolveComplaintRequest,
    user=Depends(require_department)
):
    """
    Mark a complaint as resolved with resolution notes.
    Requires: Department role
    """
    department = user.get("department")
    complaint = get_complaint_by_id(complaint_id)
    
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    # Verify the complaint is assigned to this department
    if complaint.get("assigned_to_department") != department:
        raise HTTPException(
            status_code=403,
            detail="This complaint is not assigned to your department"
        )
    
    if not request.resolution_notes or len(request.resolution_notes.strip()) < 10:
        raise HTTPException(
            status_code=400,
            detail="Resolution notes must be at least 10 characters"
        )
    
    return resolve_complaint(
        complaint_id=complaint_id,
        dept_uid=user.get("uid"),
        dept_email=user.get("email"),
        resolution_notes=request.resolution_notes
    )

@router.post("/complaints/{complaint_id}/comment")
def add_comment(
    complaint_id: str,
    request: AddCommentRequest,
    user=Depends(require_department)
):
    """
    Add a progress update/comment to a complaint.
    Requires: Department role
    """
    department = user.get("department")
    complaint = get_complaint_by_id(complaint_id)
    
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    # Verify the complaint is assigned to this department
    if complaint.get("assigned_to_department") != department:
        raise HTTPException(
            status_code=403,
            detail="This complaint is not assigned to your department"
        )
    
    return add_comment_to_complaint(
        complaint_id=complaint_id,
        user_uid=user.get("uid"),
        user_email=user.get("email"),
        comment=request.comment
    )

@router.get("/stats", response_model=DepartmentStats)
def get_department_statistics(user=Depends(require_department)):
    """
    Get statistics for department dashboard.
    Requires: Department role
    """
    department = user.get("department")
    if not department:
        raise HTTPException(
            status_code=400,
            detail="Department not found in user claims"
        )
    
    return get_department_stats(department)
