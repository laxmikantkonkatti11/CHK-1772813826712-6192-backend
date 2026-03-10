"""
Setup script to create admin and department users with proper roles.
This script should be run manually to set up initial users.

Usage:
    python setup_roles.py --create-admin email@example.com password
    python setup_roles.py --create-department email@example.com password road
    python setup_roles.py --list-users
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/..')

from firebase_admin import auth
from app.core.firebase_init import initialize_firebase
from rbac import set_user_role, UserRole, Department, get_department_display_name
import argparse

def create_admin_user(email: str, password: str):
    """Create a new admin user"""
    try:
        # Create user in Firebase Auth
        user = auth.create_user(
            email=email,
            password=password
        )
        print(f"✓ Created user: {email} (UID: {user.uid})")
        
        # Set admin role
        set_user_role(user.uid, UserRole.ADMIN)
        print(f"✓ Set role to ADMIN for {email}")
        print(f"\n✅ Admin user created successfully!")
        print(f"   Email: {email}")
        print(f"   UID: {user.uid}")
        print(f"   Role: ADMIN")
        
    except auth.EmailAlreadyExistsError:
        print(f"❌ User with email {email} already exists")
        print("   If you want to update their role, use Firebase Console or update the script")
    except Exception as e:
        print(f"❌ Error creating admin user: {e}")

def create_department_user(email: str, password: str, department_name: str):
    """Create a new department user"""
    try:
        # Validate department
        try:
            department = Department(department_name.lower())
        except ValueError:
            print(f"❌ Invalid department: {department_name}")
            print(f"   Valid departments: {[d.value for d in Department]}")
            return
        
        # Create user in Firebase Auth
        user = auth.create_user(
            email=email,
            password=password
        )
        print(f"✓ Created user: {email} (UID: {user.uid})")
        
        # Set department role
        set_user_role(user.uid, UserRole.DEPARTMENT, department)
        print(f"✓ Set role to DEPARTMENT ({get_department_display_name(department)}) for {email}")
        print(f"\n✅ Department user created successfully!")
        print(f"   Email: {email}")
        print(f"   UID: {user.uid}")
        print(f"   Role: DEPARTMENT")
        print(f"   Department: {get_department_display_name(department)}")
        
    except auth.EmailAlreadyExistsError:
        print(f"❌ User with email {email} already exists")
    except Exception as e:
        print(f"❌ Error creating department user: {e}")

def list_all_users():
    """List all users with their roles"""
    try:
        page = auth.list_users()
        print("\n📋 All Users:")
        print("-" * 80)
        
        for user in page.users:
            custom_claims = user.custom_claims or {}
            role = custom_claims.get('role', 'user')
            department = custom_claims.get('department', 'N/A')
            
            print(f"Email: {user.email}")
            print(f"  UID: {user.uid}")
            print(f"  Role: {role}")
            if department != 'N/A':
                print(f"  Department: {department}")
            print("-" * 80)
            
    except Exception as e:
        print(f"❌ Error listing users: {e}")

def main():
    parser = argparse.ArgumentParser(description='Setup users with roles for RBAC system')
    parser.add_argument('--create-admin', nargs=2, metavar=('EMAIL', 'PASSWORD'),
                       help='Create admin user')
    parser.add_argument('--create-department', nargs=3, metavar=('EMAIL', 'PASSWORD', 'DEPARTMENT'),
                       help='Create department user (dept: general, road, sanitation, water_supply, electricity, traffic)')
    parser.add_argument('--list-users', action='store_true',
                       help='List all users with their roles')
    
    args = parser.parse_args()
    
    # Initialize Firebase
    initialize_firebase()
    
    if args.create_admin:
        email, password = args.create_admin
        create_admin_user(email, password)
    elif args.create_department:
        email, password, department = args.create_department
        create_department_user(email, password, department)
    elif args.list_users:
        list_all_users()
    else:
        parser.print_help()
        print("\n" + "="*80)
        print("EXAMPLES:")
        print("="*80)
        print("Create admin user:")
        print("  python setup_roles.py --create-admin admin@civic.com AdminPass123")
        print("\nCreate department user:")
        print("  python setup_roles.py --create-department road@civic.com RoadPass123 road")
        print("\nList all users:")
        print("  python setup_roles.py --list-users")
        print("="*80)

if __name__ == "__main__":
    main()
