# Hostel Management System

A Flask + SQLite hostel management application with authentication, role-based
access, room allocation, complaint tracking/search, profile management, user
role management, and dashboard analytics.

## Technology

- Python 3
- Flask
- SQLite
- Werkzeug password hashing
- Jinja2 templates
- HTML5 and CSS Grid/Flexbox

## Project structure

```text
SE_project/
├── app.py                  # Application factory and error handlers
├── db.py                   # SQLite connection, schema, and dummy seeding
├── schema.sql              # Users, tasks, rooms, and complaints schema
├── database.db             # Existing SQLite database
├── README.md
├── .env.example
├── routes/
│   ├── __init__.py
│   ├── auth.py             # Register, login, logout
│   ├── users.py            # Profile and admin user management
│   ├── rooms.py            # Room CRUD and allocation
│   ├── complaints.py       # Complaint submit/search/status
│   └── dashboard.py        # Dashboard metrics
├── utils/
│   ├── __init__.py
│   └── decorators.py       # login_required and role decorators
├── templates/
│   ├── base.html           # Shared navigation, flash, footer
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── profile.html
│   ├── admin_users.html
│   ├── rooms.html
│   ├── room_form.html
│   ├── complaints.html
│   ├── dashboard.html
│   └── error.html
└── static/
    └── style.css           # Shared CSS variables and component styles
```

## Setup on Windows

1. Open PowerShell in the project folder.

2. Activate the existing virtual environment:

```powershell
& .\venv\Scripts\Activate.ps1
```

3. Set a production secret key. This is optional for development:

```powershell
$env:SECRET_KEY = "replace-with-a-long-random-secret"
```

4. Start the app:

```powershell
& .\venv\Scripts\python.exe .\app.py
```

5. Open:

```text
http://127.0.0.1:5000
```

If `SECRET_KEY` is not set, Flask uses `fallback-dev-key`. Never use that
fallback as a production secret.

## Application factory

`app.py` provides:

```python
create_app(test_config=None)
```

`create_app()`:

- Creates the Flask app.
- Loads `SECRET_KEY` from the environment.
- Configures `database.db` as the SQLite database.
- Registers all route blueprints.
- Registers `400`, `401`, `403`, and `404` error handlers.
- Initializes the schema with `CREATE TABLE IF NOT EXISTS`.
- Registers database teardown cleanup.

Directly running `app.py` also seeds safe dummy data.

## Database

The database file is:

```text
database.db
```

The schema contains:

- `users`
- `tasks`
- `rooms`
- `complaints`

The room service uses:

- `room_number`
- `block`
- `room_type`
- `capacity`
- `occupied_count`
- `status`
- `assigned_student_id`

The complaint service uses:

- `student_id`
- `room_number`
- `category`
- `description`
- `priority`
- `status`
- `created_at`

Every SQLite connection enables:

```sql
PRAGMA foreign_keys = ON;
```

Connections use `sqlite3.Row`, are stored in Flask `g`, and are closed by
`teardown_appcontext`.

## Roles

The application supports these roles:

- `user` - regular registered user and student-like account
- `student` - explicit student account
- `warden` - hostel warden with room/complaint management
- `admin` - full administrative access

Role behavior:

- `user` and `student` can file complaints.
- `user` and `student` see only their own complaints.
- `user` and `student` see their assigned room plus available rooms.
- `user` and `student` dashboard metrics are scoped to their own account.
- `warden` and `admin` can add/edit/delete rooms.
- `warden` and `admin` can view all complaints and update complaint status.
- Only `admin` can manage user roles through `/admin/users`.

## Dummy accounts

Directly running `app.py` seeds these accounts with `INSERT OR IGNORE`:

| Username | Email | Password | Role |
|---|---|---|---|
| `admin` | `admin@hostel.test` | `admin123` | `admin` |
| `warden` | `warden@hostel.test` | `warden123` | `warden` |
| `student1` | `student1@hostel.test` | `student123` | `student` |
| `student2` | `student2@hostel.test` | `student123` | `student` |
| `user` | `user@hostel.test` | `user123` | `user` |

The seed operation does not overwrite existing usernames or emails.

## Routes

### Authentication

| Method | Route | Access |
|---|---|---|
| GET/POST | `/register` | Public |
| GET/POST | `/login` | Public |
| GET | `/logout` | Public |

Login accepts either username or email.

### Profile and user management

| Method | Route | Access |
|---|---|---|
| GET/POST | `/profile` | Logged-in user |
| GET | `/admin/users` | Admin |
| POST | `/admin/users/<id>/role` | Admin |

Profile updates support username/email changes and optional password changes.
The current password must be verified before a password change.

### Rooms

| Method | Route | Access |
|---|---|---|
| GET | `/rooms` | Logged-in user |
| GET/POST | `/rooms/new` | Admin/Warden |
| GET/POST | `/rooms/<id>/edit` | Admin/Warden |
| POST | `/rooms/<id>/delete` | Admin/Warden |

Regular `user`/`student` accounts see:

- Their assigned room
- All available rooms

Admin/Warden accounts see all rooms and receive edit/delete actions.

### Complaints

| Method | Route | Access |
|---|---|---|
| GET | `/complaints` | Logged-in user |
| POST | `/complaints/new` | User/Student |
| POST | `/complaints/<id>/status` | Admin/Warden |

Complaint search query parameters:

- `q` - keyword matching room number or description
- `category` - Electrical, Plumbing, Wi-Fi, Cleaning, Other
- `status` - Open, In Progress, Resolved
- `priority` - High, Medium, Low

Filters may be used individually or combined. The dynamic SQL WHERE clause
uses parameterized placeholders and a parameter list.

Status transitions:

```text
Open -> In Progress -> Resolved
```

### Dashboard

| Method | Route | Access |
|---|---|---|
| GET | `/dashboard` | Logged-in user |

Admin/Warden dashboard:

- Total rooms
- Available rooms
- Full rooms
- Maintenance rooms
- Open/pending complaints
- High-priority unresolved complaints
- Occupancy percentage
- Five most recent unresolved complaints

User/Student dashboard:

- Assigned room
- Assigned room status
- Own total complaints
- Own unresolved complaints
- Own high-priority unresolved complaints
- Five most recent own unresolved complaints

## Security

- Passwords use Werkzeug `generate_password_hash` and `check_password_hash`.
- Authentication stores `user_id`, `username`, and `role` in Flask session.
- `login_required` redirects unauthenticated users to `/login`.
- `role_required` checks exact roles.
- `room_management_required` allows both `admin` and `warden`.
- Complaint visibility is scoped by `student_id`.
- Room management routes reject regular users.
- Status updates reject invalid transitions.
- SQL queries use `?` placeholders.
- Dynamic complaint filters use fixed validated clause strings plus parameters.
- SQLite foreign keys are enabled.
- `SECRET_KEY` comes from environment configuration.
- Error handlers return clean `400`, `401`, `403`, and `404` pages.

## Templates and frontend

`templates/base.html` contains:

- HTML boilerplate
- Shared navigation
- Conditional admin/warden links
- Flash message container
- Footer

Login, register, profile, admin users, rooms, room form, complaints,
dashboard, and error templates extend `base.html`.

`static/style.css` contains:

- CSS custom properties for colors, spacing, radius, and badge palettes
- Responsive navigation
- CSS Grid summary cards
- CSS progress bar
- Tables and filter bar
- Role, room, complaint, priority, and status badges
- Mobile layout adjustments

## Run syntax checks

```powershell
& .\venv\Scripts\python.exe -m py_compile .\app.py .\db.py .\routes\*.py .\utils\*.py
```

## Run the Flask development server

```powershell
& .\venv\Scripts\python.exe .\app.py
```

For production, set a long random `SECRET_KEY`, disable Flask debug mode,
use a production WSGI server, and configure database backups and permissions.
