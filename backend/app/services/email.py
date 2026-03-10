"""
Email Service Module
Handles sending email notifications to users about complaint status changes and updates.
"""

import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
env_path = Path(__file__).parents[2] / ".env"
load_dotenv(dotenv_path=env_path, override=True)

# Email configuration
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_FROM_ADDRESS = os.getenv("EMAIL_FROM_ADDRESS", "noreply@civiccomplaint.com")
EMAIL_FROM_NAME = os.getenv("EMAIL_FROM_NAME", "Civic Complaint System")

def send_email(to_email: str, subject: str, body: str) -> bool:
    """
    Send an email using SMTP.
    
    Args:
        to_email: Recipient email address
        subject: Email subject
        body: Email body (plain text)
    
    Returns:
        bool: True if email sent successfully, False otherwise
    """
    # If SMTP credentials not configured, just log and return
    if not SMTP_USERNAME or not SMTP_PASSWORD:
        print(f"[EMAIL ERROR] SMTP Credentials missing. USERNAME set: {bool(SMTP_USERNAME)}, PASSWORD set: {bool(SMTP_PASSWORD)}")
        print(f"[EMAIL] Skipping email to {to_email} - SMTP not configured")
        print(f"[EMAIL] Subject: {subject}")
        print(f"[EMAIL] Body: {body[:100]}...")
        return False
    
    print(f"[EMAIL] Attempting to send email to {to_email} via {SMTP_SERVER}:{SMTP_PORT}")
    
    try:
        # Create message
        msg = MIMEMultipart()
        msg['From'] = f"{EMAIL_FROM_NAME} <{EMAIL_FROM_ADDRESS}>"
        msg['To'] = to_email
        msg['Subject'] = subject
        
        # Add body
        msg.attach(MIMEText(body, 'plain'))
        
        # Connect to SMTP server
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()  # Enable TLS encryption
        server.login(SMTP_USERNAME, SMTP_PASSWORD)
        
        # Send email
        text = msg.as_string()
        server.sendmail(EMAIL_FROM_ADDRESS, to_email, text)
        server.quit()
        
        print(f"[EMAIL] Successfully sent email to {to_email}: {subject}")
        return True
        
    except Exception as e:
        print(f"[EMAIL] Failed to send email to {to_email}: {e}")
        return False


def send_complaint_approved_email(user_email: str, complaint_data: dict):
    """Send email when complaint is approved and assigned to department"""
    subject = f"Your Complaint Has Been Approved - #{complaint_data.get('id', 'N/A')[:8]}"
    
    body = f"""Hello,

Good news! Your complaint has been reviewed and approved by our admin team.

Complaint Details:
- Issue: {complaint_data.get('issue', 'N/A')}
- Location: {complaint_data.get('location', 'N/A')}
- Assigned To: {complaint_data.get('department', 'N/A')} Department
- Status: Approved & Assigned

Next Steps:
The {complaint_data.get('department', 'assigned')} department has been notified and will begin working on your complaint soon. You will receive updates as they progress.

Thank you for helping improve our community!

Best regards,
Civic Complaint System
"""
    
    send_email(user_email, subject, body)


def send_complaint_rejected_email(user_email: str, complaint_data: dict, reason: str):
    """Send email when complaint is rejected"""
    subject = f"Update on Your Complaint - #{complaint_data.get('id', 'N/A')[:8]}"
    
    body = f"""Hello,

We have reviewed your complaint and unfortunately, it has been rejected.

Complaint Details:
- Issue: {complaint_data.get('issue', 'N/A')}
- Location: {complaint_data.get('location', 'N/A')}
- Status: Rejected

Reason for Rejection:
{reason}

If you believe this decision was made in error or have additional information, please submit a new complaint with more details.

Best regards,
Civic Complaint System
"""
    
    send_email(user_email, subject, body)


def send_work_started_email(user_email: str, complaint_data: dict):
    """Send email when department starts working on complaint"""
    subject = f"Work Has Started on Your Complaint - #{complaint_data.get('id', 'N/A')[:8]}"
    
    body = f"""Hello,

Great news! The {complaint_data.get('assigned_to_department', 'assigned')} department has started working on your complaint.

Complaint Details:
- Issue: {complaint_data.get('issue', 'N/A')}
- Location: {complaint_data.get('location', 'N/A')}
- Status: In Progress

We will keep you updated on the progress.

Best regards,
Civic Complaint System
"""
    
    send_email(user_email, subject, body)


def send_complaint_resolved_email(user_email: str, complaint_data: dict, resolution_notes: str):
    """Send email when complaint is resolved"""
    subject = f"Your Complaint Has Been Resolved - #{complaint_data.get('id', 'N/A')[:8]}"
    
    body = f"""Hello,

Your complaint has been successfully resolved!

Complaint Details:
- Issue: {complaint_data.get('issue', 'N/A')}
- Location: {complaint_data.get('location', 'N/A')}
- Status: Resolved

Resolution Details:
{resolution_notes}

Thank you for your patience. If you have any concerns about this resolution, please feel free to contact us.

Best regards,
Civic Complaint System
"""
    
    send_email(user_email, subject, body)


def send_comment_added_email(user_email: str, complaint_data: dict, comment: str):
    """Send email when a comment/update is added to complaint"""
    subject = f"New Update on Your Complaint - #{complaint_data.get('id', 'N/A')[:8]}"
    
    body = f"""Hello,

There's a new update on your complaint from the {complaint_data.get('assigned_to_department', 'assigned')} department.

Complaint Details:
- Issue: {complaint_data.get('issue', 'N/A')}
- Location: {complaint_data.get('location', 'N/A')}
- Status: {complaint_data.get('status', 'N/A').replace('_', ' ').title()}

Latest Update:
{comment}

Best regards,
Civic Complaint System
"""
    
    send_email(user_email, subject, body)



