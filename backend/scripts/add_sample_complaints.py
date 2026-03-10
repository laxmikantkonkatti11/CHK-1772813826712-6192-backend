#!/usr/bin/env python3
"""
Script to add sample complaints for demonstration purposes.
Run this from the backend directory: python scripts/add_sample_complaints.py
"""

import sys
import os
from pathlib import Path

# Add the app directory to the path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.firebase_init import initialize_firebase
from app.core.database import create_complaint
from app.core.rbac import Department

def add_sample_complaints():
    """Add 2 sample complaints for demo purposes"""

    # Initialize Firebase
    initialize_firebase()

    # Sample complaint 1
    complaint1 = {
        "title": "Pothole on Main Street",
        "description": "Large pothole causing traffic hazards near the intersection of Main Street and Oak Avenue. Multiple vehicles have reported damage.",
        "category": "Road Maintenance",
        "department": Department.CIVIL_ENGINEERING.value,
        "latitude": 40.7128,
        "longitude": -74.0060,
        "location_description": "Main Street near Oak Avenue intersection",
        "user_uid": "sample_user_1",
        "user_email": "user1@example.com",
        "images": [],
        "priority": "High"
    }

    # Sample complaint 2
    complaint2 = {
        "title": "Street Light Outage",
        "description": "Street light at the corner of Elm Street and Pine Road has been out for over a week. Area is very dark at night, safety concern.",
        "category": "Electrical",
        "department": Department.ELECTRICAL.value,
        "latitude": 40.7589,
        "longitude": -73.9851,
        "location_description": "Elm Street and Pine Road corner",
        "user_uid": "sample_user_2",
        "user_email": "user2@example.com",
        "images": [],
        "priority": "Medium"
    }

    try:
        # Add complaints
        result1 = create_complaint(complaint1)
        print(f"Added complaint 1: {result1['id']}")

        result2 = create_complaint(complaint2)
        print(f"Added complaint 2: {result2['id']}")

        print("Sample complaints added successfully!")
        print("You can now approve/reject them from the admin dashboard.")

    except Exception as e:
        print(f"Error adding sample complaints: {e}")

if __name__ == "__main__":
    add_sample_complaints()