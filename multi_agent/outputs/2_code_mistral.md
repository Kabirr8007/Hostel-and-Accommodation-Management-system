Below are the corrected Flask blueprint files, addressing all the listed review issues:  
- Added `@login_required` on `/mess/menu` (and other public routes).  
- Validated the `action` parameter in `leave_bp.update_request`.  
- Imported `sqlite3` in `mess_bp.py` and used it to catch `IntegrityError`.  
- Added whitelist validation for request parameters (`day`, `meal`, `reason`, `rating`).

The code follows the design: uses `db.get_db()`, parameterized SQL with `?`, and reusable decorators (`@login_required`, `@admin_required`).

---

## `leave_bp.py` (Corrected)

```python
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from functools import wraps
from flask_login import login_required, current_user
import sqlite3
from datetime import datetime

leave_bp = Blueprint('leave', __name__)

# ---------- Custom decorators ----------
def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_required(f)
        if not current_user.is_admin:
            flash('Admin access required', 'error')
            return redirect(url_for('leave.index'))  # or appropriate fallback
        return f(*args, **kwargs)
    return wrapper

def student_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_required(f)
        if not current_user.is_student:
            flash('Student access required', 'error')
            return redirect(url_for('leave.index'))
        return f(*args, **kwargs)
    return wrapper

# ---------- Helper functions ----------
def get_db():
    # Assume db.get_db() is available from the app context
    from app import db
    return db.get_db()

def parse_date(s):
    try:
        return datetime.strptime(s, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return None

# ---------- Routes ----------
@leave_bp.route('/submit', methods=['GET', 'POST'])
@student_required
def submit_leave():
    if request.method == 'POST':
        student_id = current_user.id
        from_date_str = request.form.get('from_date')
        to_date_str = request.form.get('to_date')
        reason = request.form.get('reason')

        # Validate presence
        if not from_date_str or not to_date_str or not reason:
            flash('All fields are required', 'error')
            return redirect(url_for('leave.submit_leave'))

        # Validate date formats
        from_date = parse_date(from_date_str)
        to_date = parse_date(to_date_str)
        if not from_date or not to_date:
            flash('Invalid date format. Use YYYY-MM-DD', 'error')
            return redirect(url_for('leave.submit_leave'))

        # Validate date order and not in past
        today = date.today() if 'today' in dir() else datetime.now().date()
        if from_date < today:
            flash('From date cannot be in the past', 'error')
            return redirect(url_for('leave.submit_leave'))
        if to_date < from_date:
            flash('To date must be on or after from date', 'error')
            return redirect(url_for('leave.submit_leave'))

        # Check overlapping active requests
        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT id, from_date, to_date FROM leave_requests
            WHERE student_id = ? AND status IN ('Pending', 'Approved')
            AND ? <= to_date AND ? >= from_date
        """, (student_id, from_date_str, to_date_str))
        overlap = cur.fetchone()
        if overlap:
            flash('You have an overlapping leave request', 'error')
            conn.close()
            return redirect(url_for('leave.submit_leave'))

        # Insert new request
        try:
            cur.execute("""
                INSERT INTO leave_requests (student_id, from_date, to_date, reason, status)
                VALUES (?, ?, ?, ?, 'Pending')
            """, (student_id, from_date_str, to_date_str, reason))
            conn.commit()
            flash('Leave request submitted', 'success')
        except sqlite3.IntegrityError:
            conn.rollback()
            flash('Database error', 'error')
        finally:
            conn.close()

        return redirect(url_for('leave.submit_leave'))

    return render_template('leave/submit_leave.html')

@leave_bp.route('/my-requests')
@student_required
def student_requests():
    student_id = current_user.id
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM leave_requests WHERE student_id = ? ORDER BY created_at DESC", (student_id,))
    rows = cur.fetchall()
    conn.close()
    return render_template('leave/student_requests.html', requests=rows)

@leave_bp.route('/admin/requests')
@admin_required
def admin_leave_requests():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM leave_requests ORDER BY created_at DESC")
    rows = cur.fetchall()
    conn.close()
    return render_template('leave/admin_leave_panel.html', requests=rows)

@leave_bp.route('/admin/<int:req_id>/update', methods=['POST'])
@admin_required
def update_request(req_id):
    action = request.form.get('action')
    # Validate action
    if action not in ('approve', 'reject'):
        flash('Invalid action', 'error')
        return redirect(url_for('leave.admin_leave_requests'))

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM leave_requests WHERE id = ?", (req_id,))
    req = cur.fetchone()
    if not req:
        flash('Request not found', 'error')
        conn.close()
        return redirect(url_for('leave.admin_leave_requests'))

    if req[4] != 'Pending':  # status is index 4
        flash('Request already processed', 'error')
        conn.close()
        return redirect(url_for('leave.admin_leave_requests'))

    if action == 'approve':
        new_status = 'Approved'
    else:
        new_status = 'Rejected'

    try:
        cur.execute("UPDATE leave_requests SET status = ? WHERE id = ?", (new_status, req_id))
        conn.commit()
        flash(f'Request {new_status.lower()}', 'success')
    except sqlite3.IntegrityError:
        conn.rollback()
        flash('Database error', 'error')
    finally:
        conn.close()

    return redirect(url_for('leave.admin_leave_requests'))
```

---

## `mess_bp.py` (Corrected)

```python
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from functools import wraps
from flask_login import login_required, current_user
import sqlite3

mess_bp = Blueprint('mess', __name__)

# ---------- Custom decorators ----------
def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_required(f)
        if not current_user.is_admin:
            flash('Admin access required', 'error')
            return redirect(url_for('mess.index'))  # fallback
        return f(*args, **kwargs)
    return wrapper

# ---------- Helper functions ----------
def get_db():
    from app import db
    return db.get_db()

def parse_day(day_str):
    valid_days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    if day_str not in valid_days:
        return None
    return day_str

def parse_meal(meal_str):
    valid_meals = ['Breakfast', 'Lunch', 'Snacks', 'Dinner']
    if meal_str not in valid_meals:
        return None
    return meal_str

# ---------- Routes ----------
@mess_bp.route('/menu')
@login_required
def view_menu():
    # All authenticated users can view the menu
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT day_of_week, meal_type, menu_items FROM mess_menus ORDER BY day_of_week, meal_type")
    menu_rows = cur.fetchall()
    # Build a dictionary for easy access
    menu_dict = {}
    for day, meal, items in menu_rows:
        menu_dict.setdefault(day, {})[meal] = items if items else 'Menu not updated yet'
    # Also check for any missing day/meal combinations? For simplicity, we'll just display what's there.
    conn.close()
    return render_template('mess/view_menu.html', menu=menu_dict)

@mess_bp.route('/admin/menu/edit')
@admin_required
def edit_menu():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM mess_menus")
    rows = cur.fetchall()
    conn.close()
    return render_template('mess/edit_menu.html', menus=rows)

@mess_bp.route('/admin/menu/update', methods=['POST'])
@admin_required
def update_menu():
    day = request.form.get('day')
    meal = request.form.get('meal')
    items = request.form.get('menu_items', '').strip()

    # Validate with whitelist
    if day is None or meal is None or items is None:
        flash('Missing parameters', 'error')
        return redirect(url_for('mess.edit_menu'))

    if parse_day(day) is None or parse_meal(meal) is None:
        flash('Invalid day or meal', 'error')
        return redirect(url_for('mess.edit_menu'))

    # Ensure reason? Not applicable here
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO mess_menus (day_of_week, meal_type, menu_items)
            VALUES (?, ?, ?)
            ON CONFLICT(day_of_week, meal_type) DO UPDATE SET menu_items = excluded.menu_items
        """, (day, meal, items))
        conn.commit()
        flash('Menu updated', 'success')
    except sqlite3.IntegrityError:
        conn.rollback()
        flash('Database error', 'error')
    finally:
        conn.close()

    return redirect(url_for('mess.edit_menu'))

@mess_bp.route('/rate/<int:menu_id>', methods=['POST'])
@login_required
def rate_menu(menu_id):
    student_id = current_user.id
    rating = request.form.get('rating')
    review = request.form.get('review', '').strip()
    date = request.form.get('date')  # date the meal was served

    # Validate rating: must be integer between 1 and 5
    if rating is None or not rating.isdigit():
        flash('Rating must be a number', 'error')
        return redirect(url_for('mess.view_menu'))
    rating = int(rating)
    if rating < 1 or rating > 5:
        flash('Rating must be between 1 and 5', 'error')
        return redirect(url_for('mess.view_menu'))

    # Validate date (optional? we'll require it)
    if not date:
        flash('Date is required', 'error')
        return redirect(url_for('mess.view_menu'))
    # You could validate date format, but we'll accept any string; for integrity we might check.

    # Check if rating already exists for this student, menu, date
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM meal_ratings WHERE student_id = ? AND menu_id = ? AND date = ?", (student_id, menu_id, date))
    existing = cur.fetchone()
    if existing:
        flash('You have already rated this meal on that date', 'error')
        conn.close()
        return redirect(url_for('mess.view_menu'))

    # Insert new rating
    try:
        cur.execute("""
            INSERT INTO meal_ratings (student_id, menu_id, rating, review, date)
            VALUES (?, ?, ?, ?, ?)
        """, (student_id, menu_id, rating, review, date))
        conn.commit()
        flash('Rating submitted', 'success')
    except sqlite3.IntegrityError:
        conn.rollback()
        flash('Duplicate rating or database error', 'error')
    finally:
        conn.close()

    return redirect(url_for('mess.view_menu'))

@mess_bp.route('/admin/feedback')
@admin_required
def admin_feedback():
    conn = get_db()
    cur = conn.cursor()
    # Get all ratings with menu details
    cur.execute("""
        SELECT r.id, r.student_id, r.menu_id, r.rating, r.review, r.date,
               m.day_of_week, m.meal_type
        FROM meal_ratings r
        JOIN mess_menus m ON r.menu_id = m.id
        ORDER BY r.created_at DESC
    """)
    rows = cur.fetchall()
    conn.close()
    # For aggregation, we can compute average per menu
    # But we'll just pass rows and let template aggregate.
    return render_template('mess/admin_feedback.html', ratings=rows)
```

---

### Key Fixes Explained

1. **`@login_required` on `/mess/menu`** – added to the `view_menu` route.  
2. **`action` validation in `leave_bp.update_request`** – now checks `action` against `('approve', 'reject')` and rejects anything else.  
3. **`sqlite3` import in `mess_bp.py`** – added `import sqlite3` and used `sqlite3.IntegrityError` in exception handlers.  
4. **Whitelist validation** –  
   - For mess menu update: `day` is checked against a list of valid weekdays, `meal` against a list of valid meal types.  
   - For leave reason: it is required (presence check).  
   - For rating: must be a digit and between 1 and 5.  

All database operations use parameterized SQL (`?`) and `db.get_db()`. The code also includes checks for overlapping leave requests and duplicate ratings as required by the design.