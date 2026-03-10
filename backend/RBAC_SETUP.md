# Role-Based Access Control (RBAC) Setup Guide

## Overview

This system implements three user roles:
- **User (Citizen)**: Submit complaints
- **Admin**: Approve/reject complaints
- **Department**: Handle assigned complaints

## Creating Admin and Department Users

### Prerequisites
- Firebase credentials configured
- Backend server dependencies installed

### Creating an Admin User

```bash
cd scripts
python setup_roles.py --create-admin admin@civic.com SecurePassword123
```

### Creating Department Users

Available departments: `general`, `road`, `sanitation`, `water_supply`, `electricity`, `traffic`

```bash
# Road Department
python setup_roles.py --create-department road@civic.com RoadPass123 road

# Sanitation Department
python setup_roles.py --create-department sanitation@civic.com SanitationPass123 sanitation

# Water Supply Department
python setup_roles.py --create-department water@civic.com WaterPass123 water_supply

# Electricity Department
python setup_roles.py --create-department electricity@civic.com ElecPass123 electricity

# Traffic Department
python setup_roles.py --create-department traffic@civic.com TrafficPass123 traffic

# General Department
python setup_roles.py --create-department general@civic.com GeneralPass123 general
```

### Listing All Users

```bash
python setup_roles.py --list-users
```

## Workflow

1. **User submits complaint** → Status: `pending_approval`
2. **Admin reviews** → Approves or Rejects
3. **If approved** → Status: `assigned` → Routed to department
4. **Department handles** → Status: `in_progress` → `resolved`

## API Endpoints

### User Endpoints
- `POST /complaints/` - Submit complaint (requires: user role)
- `GET /complaints/my-complaints` - View own complaints
- `GET /complaints/{id}` - View specific complaint

### Admin Endpoints
- `GET /admin/complaints/pending` - View pending complaints
- `POST /admin/complaints/{id}/approve` - Approve complaint
- `POST /admin/complaints/{id}/reject` - Reject complaint
- `GET /admin/stats` - Dashboard statistics

### Department Endpoints
- `GET /department/complaints` - View assigned complaints
- `POST /department/complaints/{id}/start` - Start work
- `POST /department/complaints/{id}/resolve` - Resolve complaint
- `POST /department/complaints/{id}/comment` - Add update
- `GET /department/stats` - Department statistics

## Testing

1. Register a regular user via `/auth/register`
2. Login and submit a complaint
3. Login as admin and approve the complaint
4. Login as department user and mark as in progress
5. Resolve the complaint with notes
