from firebase_admin import firestore
import uuid
import math
from datetime import datetime
from fastapi import HTTPException
import firebase_admin
from .rbac import ComplaintStatus, Department
from typing import Optional, List
from ..services import email as email_service  # Import email service for notifications

# Ensure firebase is initialized before calling this (in main.py or auth.py)

def get_db():
    try:
        db = firestore.client()
        return db
    except ValueError as e:
         # This might happen if called before app init
         print(f"Error getting Firestore client: {e}")
         return None

def _add_activity_log(complaint_data: dict, action: str, by_uid: str, by_email: str, notes: Optional[str] = None):
    """Helper function to add activity log entry"""
    if "activity_log" not in complaint_data:
        complaint_data["activity_log"] = []
    
    log_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "action": action,
        "by_uid": by_uid,
        "by_email": by_email
    }
    if notes:
        log_entry["notes"] = notes
    
    complaint_data["activity_log"].append(log_entry)

def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great circle distance between two points 
    on the earth (specified in decimal degrees) in meters.
    """
    # Convert decimal degrees to radians 
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])

    # Haversine formula 
    dlon = lon2 - lon1 
    dlat = lat2 - lat1 
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    c = 2 * math.asin(math.sqrt(a)) 
    r = 6371 * 1000 # Radius of earth in meters
    return c * r

def find_active_duplicate(lat: float, lon: float, issue: str = None) -> Optional[dict]:
    """
    Find an active complaint within 20 meters of the given location.
    Active means not RESOLVED or REJECTED.
    """
    db = get_db()
    if not db:
        return None
    
    try:
        # Fetch complaints that are NOT resolved or rejected
        # Note: Firestore inequality filters are limited. It's often better to fetch active statuses.
        # But since we have multiple active statuses (PENDING_APPROVAL, APPROVED, ASSIGNED, IN_PROGRESS),
        # and Firestore allows "in" query for up to 10 values.
        
        active_statuses = [
            ComplaintStatus.PENDING_APPROVAL.value,
            ComplaintStatus.APPROVED.value,
            ComplaintStatus.ASSIGNED.value,
            ComplaintStatus.IN_PROGRESS.value
        ]
        
        complaints_ref = db.collection("complaints").where(filter=firestore.FieldFilter("status", "in", active_statuses))
        docs = complaints_ref.stream()
        
        for doc in docs:
            c = doc.to_dict()
            c_lat = c.get("latitude")
            c_lon = c.get("longitude")
            
            if c_lat is not None and c_lon is not None:
                distance = calculate_distance(lat, lon, c_lat, c_lon)
                if distance <= 20: # 20 meters threshold
                    # Found a duplicate!
                    return c
                    
        return None
    except Exception as e:
        print(f"Error checking for duplicates: {e}")
        return None

def create_complaint(complaint_data: dict):
    """Create a new complaint. Checks for duplicates first."""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    # Check for duplicates
    lat = complaint_data.get("latitude")
    lon = complaint_data.get("longitude")
    
    if lat is not None and lon is not None:
        duplicate = find_active_duplicate(lat, lon)
        if duplicate:
             # Return the existing duplicate but mark it
             duplicate["is_duplicate"] = True
             return duplicate

    # Generate a unique ID
    complaint_id = str(uuid.uuid4())
    complaint_data["id"] = complaint_id
    complaint_data["timestamp"] = datetime.utcnow().isoformat()
    complaint_data["status"] = ComplaintStatus.PENDING_APPROVAL.value
    complaint_data["subscribers"] = [] # Initialize subscribers list
    
    # Initialize activity log
    _add_activity_log(
        complaint_data,
        action="submitted",
        by_uid=complaint_data.get("user_uid", ""),
        by_email=complaint_data.get("user_email", ""),
        notes="Complaint submitted and awaiting admin approval"
    )
    
    try:
        doc_ref = db.collection("complaints").document(complaint_id)
        doc_ref.set(complaint_data)
        return complaint_data
    except Exception as e:
        print(f"Error saving complaint: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to save complaint: {e}")

def subscribe_to_complaint(complaint_id: str, user_email: str) -> bool:
    """Subscribe a user to a complaint's updates"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        doc_ref = db.collection("complaints").document(complaint_id)
        complaint = doc_ref.get()
        
        if not complaint.exists:
            raise HTTPException(status_code=404, detail="Complaint not found")
            
        complaint_data = complaint.to_dict()
        subscribers = complaint_data.get("subscribers", [])
        
        print(f"DEBUG: Subscribing {user_email} to {complaint_id}. Current subscribers: {subscribers}")

        if user_email not in subscribers:
            subscribers.append(user_email)
            doc_ref.update({"subscribers": subscribers})
            print(f"DEBUG: Updated subscribers: {subscribers}")
            return True
        
        print(f"DEBUG: Already subscribed.")
        return False # Already subscribed
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error subscribing to complaint: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to subscribe: {e}")


def get_all_complaints():
    """Get all complaints (admin view)"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        complaints_ref = db.collection("complaints")
        docs = complaints_ref.stream()
        complaints = [doc.to_dict() for doc in docs]
        # Sort by timestamp desc
        complaints.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return complaints
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Failed to fetch complaints: {e}")

def get_complaints_by_status(status: ComplaintStatus) -> List[dict]:
    """Get complaints filtered by status"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        complaints_ref = db.collection("complaints").where(filter=firestore.FieldFilter("status", "==", status.value))
        docs = complaints_ref.stream()
        complaints = [doc.to_dict() for doc in docs]
        complaints.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return complaints
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch complaints: {e}")

def get_complaints_by_department(department: str) -> List[dict]:
    """Get complaints assigned to a specific department (only active: assigned or in_progress)"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        # Get complaints that are assigned to this department and not resolved
        complaints_ref = db.collection("complaints").where(filter=firestore.FieldFilter("assigned_to_department", "==", department))
        docs = complaints_ref.stream()
        complaints = [doc.to_dict() for doc in docs]

        print(department)
        print(complaints)
        # Filter for active statuses (assigned or in_progress)
        active_complaints = [
            c for c in complaints 
            if c.get("status") in [ComplaintStatus.ASSIGNED.value, ComplaintStatus.IN_PROGRESS.value]
        ]
        active_complaints.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return active_complaints
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch complaints: {e}")

def get_all_complaints_by_department(department: str) -> List[dict]:
    """Get all complaints assigned to a specific department (includes all statuses: assigned, in_progress, resolved)"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        complaints_ref = db.collection("complaints").where(filter=firestore.FieldFilter("assigned_to_department", "==", department))
        docs = complaints_ref.stream()
        complaints = [doc.to_dict() for doc in docs]
        complaints.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return complaints
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch complaints: {e}")

def get_complaints_by_department_and_status(department: str, status: ComplaintStatus) -> List[dict]:
    """Get complaints for a specific department filtered by status"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        # Query with both department and status filters
        complaints_ref = db.collection("complaints")\
            .where(filter=firestore.FieldFilter("assigned_to_department", "==", department))\
            .where(filter=firestore.FieldFilter("status", "==", status.value))
        docs = complaints_ref.stream()
        complaints = [doc.to_dict() for doc in docs]
        complaints.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return complaints
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch complaints: {e}")

def get_user_complaints(user_uid: str) -> List[dict]:
    """Get complaints submitted by a specific user"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        # Use keyword arguments for filter to avoid UserWarning
        complaints_ref = db.collection("complaints").where(filter=firestore.FieldFilter("user_uid", "==", user_uid))
        docs = complaints_ref.stream()
        complaints = [doc.to_dict() for doc in docs]
        complaints.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return complaints
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch complaints: {e}")

def get_complaint_by_id(complaint_id: str) -> Optional[dict]:
    """Get a single complaint by ID"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        doc_ref = db.collection("complaints").document(complaint_id)
        doc = doc_ref.get()
        if doc.exists:
            return doc.to_dict()
        return None
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch complaint: {e}")

def approve_complaint(complaint_id: str, admin_uid: str, admin_email: str, notes: Optional[str] = None):
    """Admin approves a complaint and assigns it to department"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        doc_ref = db.collection("complaints").document(complaint_id)
        complaint = doc_ref.get()
        
        if not complaint.exists:
            raise HTTPException(status_code=404, detail="Complaint not found")
        
        complaint_data = complaint.to_dict()
        
        # Verify current status
        if complaint_data.get("status") != ComplaintStatus.PENDING_APPROVAL.value:
            raise HTTPException(status_code=400, detail="Complaint is not pending approval")
        
        # Update status and assign to department
        updates = {
            "status": ComplaintStatus.ASSIGNED.value,
            "approved_by": admin_uid,
            "approved_at": datetime.utcnow().isoformat(),
            "assigned_to_department": complaint_data.get("department"),  # Use AI-suggested department
            "assigned_at": datetime.utcnow().isoformat()
        }
        
        # Add activity log
        complaint_data.update(updates)
        _add_activity_log(
            complaint_data,
            action="approved",
            by_uid=admin_uid,
            by_email=admin_email,
            notes=notes or f"Approved and assigned to {complaint_data.get('department')} department"
        )
        
        doc_ref.update(complaint_data)
        
        # Send email notification to user
        try:
            user_email = complaint_data.get("user_email")
            if user_email:
                email_service.send_complaint_approved_email(user_email, complaint_data)
                
            # Notify subscribers
            subscribers = complaint_data.get("subscribers", [])
            for sub_email in subscribers:
                if sub_email != user_email: # Don't send double email if owner is subscribed (though unlikely logic-wise, good safety)
                     # For now reusing the approved email template or we could make a generic "update" one.
                     # Using the same one is fine for MVP.
                     email_service.send_complaint_approved_email(sub_email, complaint_data)
        except Exception as email_error:
            print(f"Failed to send approval email: {email_error}")
        
        return complaint_data
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error approving complaint: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to approve complaint: {e}")

def reject_complaint(complaint_id: str, admin_uid: str, admin_email: str, reason: str):
    """Admin rejects a complaint"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        doc_ref = db.collection("complaints").document(complaint_id)
        complaint = doc_ref.get()
        
        if not complaint.exists:
            raise HTTPException(status_code=404, detail="Complaint not found")
        
        complaint_data = complaint.to_dict()
        
        # Verify current status
        if complaint_data.get("status") != ComplaintStatus.PENDING_APPROVAL.value:
            raise HTTPException(status_code=400, detail="Complaint is not pending approval")
        
        # Update status
        updates = {
            "status": ComplaintStatus.REJECTED.value,
            "rejected_by": admin_uid,
            "rejected_at": datetime.utcnow().isoformat(),
            "rejection_reason": reason
        }
        
        complaint_data.update(updates)
        _add_activity_log(
            complaint_data,
            action="rejected",
            by_uid=admin_uid,
            by_email=admin_email,
            notes=f"Rejected: {reason}"
        )
        
        doc_ref.update(complaint_data)
        
        # Send email notification to user
        try:
            user_email = complaint_data.get("user_email")
            if user_email:
                email_service.send_complaint_rejected_email(user_email, complaint_data, reason)
            
            # Notify subscribers
            subscribers = complaint_data.get("subscribers", [])
            for sub_email in subscribers:
                if sub_email != user_email:
                     email_service.send_complaint_rejected_email(sub_email, complaint_data, reason)

        except Exception as email_error:
            print(f"Failed to send rejection email: {email_error}")
        
        return complaint_data
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error rejecting complaint: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to reject complaint: {e}")

def start_work_on_complaint(complaint_id: str, dept_uid: str, dept_email: str, notes: Optional[str] = None):
    """Department starts work on an assigned complaint"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        doc_ref = db.collection("complaints").document(complaint_id)
        complaint = doc_ref.get()
        
        if not complaint.exists:
            raise HTTPException(status_code=404, detail="Complaint not found")
        
        complaint_data = complaint.to_dict()
        
        # Verify current status
        if complaint_data.get("status") != ComplaintStatus.ASSIGNED.value:
            raise HTTPException(status_code=400, detail="Complaint is not in assigned status")
        
        # Update status
        updates = {
            "status": ComplaintStatus.IN_PROGRESS.value,
            "work_started_at": datetime.utcnow().isoformat(),
            "work_started_by": dept_uid
        }
        
        complaint_data.update(updates)
        _add_activity_log(
            complaint_data,
            action="started",
            by_uid=dept_uid,
            by_email=dept_email,
            notes=notes or "Work started on complaint"
        )
        
        doc_ref.update(complaint_data)
        
        # Send email notification to user
        try:
            user_email = complaint_data.get("user_email")
            if user_email:
                email_service.send_work_started_email(user_email, complaint_data)
            
            # Notify subscribers
            subscribers = complaint_data.get("subscribers", [])
            for sub_email in subscribers:
                if sub_email != user_email:
                     email_service.send_work_started_email(sub_email, complaint_data)

        except Exception as email_error:
            print(f"Failed to send work started email: {email_error}")
        
        return complaint_data
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error starting work: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to start work: {e}")

def resolve_complaint(complaint_id: str, dept_uid: str, dept_email: str, resolution_notes: str):
    """Department resolves a complaint"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        doc_ref = db.collection("complaints").document(complaint_id)
        complaint = doc_ref.get()
        
        if not complaint.exists:
            raise HTTPException(status_code=404, detail="Complaint not found")
        
        complaint_data = complaint.to_dict()
        
        # Verify current status
        if complaint_data.get("status") not in [ComplaintStatus.ASSIGNED.value, ComplaintStatus.IN_PROGRESS.value]:
            raise HTTPException(status_code=400, detail="Complaint cannot be resolved from current status")
        
        # Update status
        updates = {
            "status": ComplaintStatus.RESOLVED.value,
            "resolved_by": dept_uid,
            "resolved_at": datetime.utcnow().isoformat(),
            "resolution_notes": resolution_notes
        }
        
        complaint_data.update(updates)
        _add_activity_log(
            complaint_data,
            action="resolved",
            by_uid=dept_uid,
            by_email=dept_email,
            notes=f"Resolved: {resolution_notes}"
        )
        
        doc_ref.update(complaint_data)
        
        # Send email notification to user
        try:
            user_email = complaint_data.get("user_email")
            if user_email:
                email_service.send_complaint_resolved_email(user_email, complaint_data, resolution_notes)
            
            # Notify subscribers
            subscribers = complaint_data.get("subscribers", [])
            for sub_email in subscribers:
                if sub_email != user_email:
                     email_service.send_complaint_resolved_email(sub_email, complaint_data, resolution_notes)

        except Exception as email_error:
            print(f"Failed to send resolution email: {email_error}")
        
        return complaint_data
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error resolving complaint: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to resolve complaint: {e}")

def add_comment_to_complaint(complaint_id: str, user_uid: str, user_email: str, comment: str):
    """Add a comment/update to a complaint"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        doc_ref = db.collection("complaints").document(complaint_id)
        complaint = doc_ref.get()
        
        if not complaint.exists:
            raise HTTPException(status_code=404, detail="Complaint not found")
        
        complaint_data = complaint.to_dict()
        
        _add_activity_log(
            complaint_data,
            action="comment",
            by_uid=user_uid,
            by_email=user_email,
            notes=comment
        )
        
        doc_ref.update({"activity_log": complaint_data["activity_log"]})
        
        # Send email notification to user
        try:
            user_email = complaint_data.get("user_email")
            if user_email:
                email_service.send_comment_added_email(user_email, complaint_data, comment)
            
            # Notify subscribers
            subscribers = complaint_data.get("subscribers", [])
            for sub_email in subscribers:
                if sub_email != user_email:
                     email_service.send_comment_added_email(sub_email, complaint_data, comment)

        except Exception as email_error:
            print(f"Failed to send comment email: {email_error}")
        
        return complaint_data
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error adding comment: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to add comment: {e}")

def get_admin_stats() -> dict:
    """Get statistics for admin dashboard"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        all_complaints = get_all_complaints()
        
        stats = {
            "total_complaints": len(all_complaints),
            "pending_approval": len([c for c in all_complaints if c.get("status") == ComplaintStatus.PENDING_APPROVAL.value]),
            # Fix: 'approved' count should reflect 'assigned' status as per approve_complaint workflow
            "approved": len([c for c in all_complaints if c.get("status") == ComplaintStatus.ASSIGNED.value]),
            "rejected": len([c for c in all_complaints if c.get("status") == ComplaintStatus.REJECTED.value]),
            "in_progress": len([c for c in all_complaints if c.get("status") == ComplaintStatus.IN_PROGRESS.value]),
            "resolved": len([c for c in all_complaints if c.get("status") == ComplaintStatus.RESOLVED.value])
        }
        
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {e}")

def get_department_stats(department: str) -> dict:
    """Get statistics for department dashboard"""
    db = get_db()
    if not db:
        raise HTTPException(status_code=500, detail="Database connection failed")
    
    try:
        dept_complaints = db.collection("complaints").where("assigned_to_department", "==", department).stream()
        complaints = [doc.to_dict() for doc in dept_complaints]
        
        stats = {
            "assigned_complaints": len([c for c in complaints if c.get("status") == ComplaintStatus.ASSIGNED.value]),
            "in_progress": len([c for c in complaints if c.get("status") == ComplaintStatus.IN_PROGRESS.value]),
            "resolved": len([c for c in complaints if c.get("status") == ComplaintStatus.RESOLVED.value]),
            "department_name": department
        }
        
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get department stats: {e}")
