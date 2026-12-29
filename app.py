import sqlite3
from functools import wraps

from flask import (
    abort,
    flash,
    Flask,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = 'dev-baseline-secret-key'
DATABASE = 'database.db'


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    with open('schema.sql', 'r') as f:
        conn.executescript(f.read())
    conn.close()


def seed_dummy_data():
    conn = get_db()
    dummy_users = [
        (
            'admin',
            'admin@hostel.test',
            generate_password_hash('admin123'),
            'admin',
        ),
        (
            'warden',
            'warden@hostel.test',
            generate_password_hash('warden123'),
            'warden',
        ),
        (
            'student1',
            'student1@hostel.test',
            generate_password_hash('student123'),
            'student',
        ),
        (
            'student2',
            'student2@hostel.test',
            generate_password_hash('student123'),
            'student',
        ),
        (
            'user',
            'user@hostel.test',
            generate_password_hash('user123'),
            'user',
        ),
    ]
    for username, email, password_hash, role in dummy_users:
        conn.execute(
            'INSERT OR IGNORE INTO users '
            '(username, email, password_hash, role) VALUES (?, ?, ?, ?)',
            (username, email, password_hash, role),
        )

    student1 = conn.execute(
        'SELECT id FROM users WHERE username = ?',
        ('student1',),
    ).fetchone()
    student2 = conn.execute(
        'SELECT id FROM users WHERE username = ?',
        ('student2',),
    ).fetchone()
    dummy_rooms = [
        ('A101', 'A', 'Single', 1, 1, 'Full', student1['id']),
        ('A102', 'A', 'Double', 2, 1, 'Available', student2['id']),
        ('B201', 'B', 'Triple', 3, 0, 'Available', None),
        ('C301', 'C', 'Double', 2, 2, 'Full', None),
        ('C302', 'C', 'Single', 1, 0, 'Maintenance', None),
    ]
    for room in dummy_rooms:
        conn.execute(
            'INSERT OR IGNORE INTO rooms '
            '(room_number, block, room_type, capacity, occupied_count, '
            'status, assigned_student_id) VALUES (?, ?, ?, ?, ?, ?, ?)',
            room,
        )
    dummy_complaints = [
        (
            student1['id'],
            'A101',
            'Electrical',
            'Power socket near the desk is not working.',
            'High',
            'Open',
            '2026-12-28 09:15:00',
        ),
        (
            student1['id'],
            'A101',
            'Wi-Fi',
            'Wi-Fi disconnects frequently in the room.',
            'Medium',
            'In Progress',
            '2026-12-27 18:30:00',
        ),
        (
            student2['id'],
            'A102',
            'Cleaning',
            'Common bathroom needs cleaning.',
            'Low',
            'Resolved',
            '2026-12-26 11:00:00',
        ),
    ]
    for complaint in dummy_complaints:
        exists = conn.execute(
            'SELECT id FROM complaints '
            'WHERE student_id = ? AND room_number = ? '
            'AND description = ?',
            (complaint[0], complaint[1], complaint[3]),
        ).fetchone()
        if exists is None:
            conn.execute(
                'INSERT INTO complaints '
                '(student_id, room_number, category, description, '
                'priority, status, created_at) '
                'VALUES (?, ?, ?, ?, ?, ?, ?)',
                complaint,
            )
    conn.commit()
    conn.close()


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access that page.', 'warning')
            return redirect(url_for('login'))
        return view(*args, **kwargs)
    return wrapped_view


def role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in to access that page.', 'warning')
                return redirect(url_for('login'))
            if session.get('role') != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped_view
    return decorator


def room_management_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access that page.', 'warning')
            return redirect(url_for('login'))
        if session.get('role') not in ('admin', 'warden'):
            abort(403)
        return view(*args, **kwargs)
    return wrapped_view


def validate_room_form():
    room_number = request.form.get('room_number', '').strip()
    block = request.form.get('block', '')
    room_type = request.form.get('room_type', '')
    capacity = request.form.get('capacity', '').strip()
    status_value = request.form.get('status', '')
    assigned_student_id = (
        request.form.get('assigned_student_id', '').strip() or None
    )

    if not room_number:
        return None, 'Room number is required.'
    if block not in ('A', 'B', 'C'):
        return None, 'Invalid block selected.'
    if room_type not in ('Single', 'Double', 'Triple'):
        return None, 'Invalid room type selected.'
    if status_value not in ('Available', 'Full', 'Maintenance'):
        return None, 'Invalid status selected.'
    try:
        capacity = int(capacity)
    except ValueError:
        return None, 'Capacity must be an integer.'
    if capacity < 1:
        return None, 'Capacity must be at least 1.'

    if assigned_student_id is not None:
        try:
            assigned_student_id = int(assigned_student_id)
        except ValueError:
            return None, 'Invalid assigned student.'
        conn = get_db()
        student = conn.execute(
            'SELECT id FROM users '
            'WHERE id = ? AND role IN (?, ?)',
            (assigned_student_id, 'student', 'user'),
        ).fetchone()
        conn.close()
        if student is None:
            return None, 'Invalid assigned student.'

    return {
        'room_number': room_number,
        'block': block,
        'room_type': room_type,
        'capacity': capacity,
        'status': status_value,
        'assigned_student_id': assigned_student_id,
    }, None


def validate_complaint_form():
    room_number = request.form.get('room_number', '').strip()
    category = request.form.get('category', '')
    description = request.form.get('description', '').strip()
    priority = request.form.get('priority', '')

    if not room_number:
        return None, 'Room number is required.'
    if category not in (
        'Electrical',
        'Plumbing',
        'Wi-Fi',
        'Cleaning',
        'Other',
    ):
        return None, 'Invalid category selected.'
    if not description:
        return None, 'Description is required.'
    if priority not in ('High', 'Medium', 'Low'):
        return None, 'Invalid priority selected.'

    return {
        'room_number': room_number,
        'category': category,
        'description': description,
        'priority': priority,
    }, None


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not username or not email or not password or not confirm_password:
            flash('All fields are required.', 'error')
        elif password != confirm_password:
            flash('Passwords do not match.', 'error')
        else:
            conn = get_db()
            existing = conn.execute(
                'SELECT id FROM users '
                'WHERE lower(username) = lower(?) OR lower(email) = lower(?)',
                (username, email),
            ).fetchone()
            if existing:
                flash('Username or email is already registered.', 'error')
            else:
                try:
                    conn.execute(
                        'INSERT INTO users (username, email, password_hash, role) '
                        'VALUES (?, ?, ?, ?)',
                        (
                            username,
                            email,
                            generate_password_hash(password),
                            'user',
                        ),
                    )
                    conn.commit()
                except sqlite3.IntegrityError:
                    conn.rollback()
                    flash('Username or email is already registered.', 'error')
                else:
                    flash('Registration successful. Please log in.', 'success')
                    conn.close()
                    return redirect(url_for('login'))
            conn.close()

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form.get('identifier', '').strip()
        email_identifier = identifier.lower()
        password = request.form.get('password', '')

        if not identifier or not password:
            flash('Email/username and password are required.', 'error')
        else:
            conn = get_db()
            user = conn.execute(
                'SELECT id, username, email, password_hash, role FROM users '
                'WHERE lower(email) = ? OR username = ?',
                (email_identifier, identifier),
            ).fetchone()
            conn.close()

            if user is None or not check_password_hash(
                user['password_hash'], password
            ):
                flash('Invalid email/username or password.', 'error')
            else:
                session.clear()
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['role'] = user['role']
                flash('Logged in successfully.', 'success')
                return redirect(url_for('home'))

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user_id = session['user_id']
    conn = get_db()

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not username or not email:
            flash('Username and email are required.', 'error')
        else:
            existing = conn.execute(
                'SELECT id FROM users '
                'WHERE id != ? AND '
                '(lower(username) = lower(?) OR lower(email) = lower(?))',
                (user_id, username, email),
            ).fetchone()

            if existing:
                flash('Username or email is already in use.', 'error')
            else:
                password_fields = (
                    current_password,
                    new_password,
                    confirm_password,
                )
                change_password = any(password_fields)

                if change_password and not all(password_fields):
                    flash(
                        'Complete all password fields to change your password.',
                        'error',
                    )
                elif change_password and new_password != confirm_password:
                    flash('New passwords do not match.', 'error')
                else:
                    user = conn.execute(
                        'SELECT password_hash FROM users WHERE id = ?',
                        (user_id,),
                    ).fetchone()
                    password_hash = user['password_hash']

                    if (
                        change_password
                        and not check_password_hash(
                            password_hash, current_password
                        )
                    ):
                        flash('Current password is incorrect.', 'error')
                    else:
                        try:
                            if change_password:
                                password_hash = generate_password_hash(
                                    new_password
                                )
                                conn.execute(
                                    'UPDATE users SET username = ?, email = ?, '
                                    'password_hash = ? WHERE id = ?',
                                    (
                                        username,
                                        email,
                                        password_hash,
                                        user_id,
                                    ),
                                )
                            else:
                                conn.execute(
                                    'UPDATE users SET username = ?, email = ? '
                                    'WHERE id = ?',
                                    (username, email, user_id),
                                )
                            conn.commit()
                        except sqlite3.IntegrityError:
                            conn.rollback()
                            flash(
                                'Username or email is already in use.',
                                'error',
                            )
                        else:
                            session['username'] = username
                            flash(
                                'Profile updated successfully.',
                                'success',
                            )
                            conn.close()
                            return redirect(url_for('profile'))

    user = conn.execute(
        'SELECT id, username, email, role FROM users WHERE id = ?',
        (user_id,),
    ).fetchone()
    conn.close()
    return render_template('profile.html', user=user)


@app.route('/admin/users')
@role_required('admin')
def admin_users():
    conn = get_db()
    users = conn.execute(
        'SELECT id, username, email, role FROM users ORDER BY id'
    ).fetchall()
    conn.close()
    return render_template('admin_users.html', users=users)


@app.route('/admin/users/<int:user_id>/role', methods=['POST'])
@role_required('admin')
def update_user_role(user_id):
    role = request.form.get('role', '')
    if role not in ('user', 'admin', 'student', 'warden'):
        flash('Invalid role selected.', 'error')
        return redirect(url_for('admin_users'))

    if user_id == session['user_id'] and role != 'admin':
        flash('You cannot remove your own admin role.', 'error')
        return redirect(url_for('admin_users'))

    conn = get_db()
    user = conn.execute(
        'SELECT id FROM users WHERE id = ?',
        (user_id,),
    ).fetchone()
    if user is None:
        conn.close()
        abort(404)

    conn.execute(
        'UPDATE users SET role = ? WHERE id = ?',
        (role, user_id),
    )
    conn.commit()
    conn.close()
    flash('User role updated successfully.', 'success')
    return redirect(url_for('admin_users'))


@app.route('/rooms')
@login_required
def rooms():
    conn = get_db()
    if session.get('role') in ('admin', 'warden'):
        room_rows = conn.execute(
            'SELECT r.id, r.room_number, r.block, r.room_type, '
            'r.capacity, r.occupied_count, r.status, '
            'u.username AS assigned_student FROM rooms r '
            'LEFT JOIN users u ON r.assigned_student_id = u.id '
            'ORDER BY r.block, r.room_number'
        ).fetchall()
    else:
        room_rows = conn.execute(
            'SELECT r.id, r.room_number, r.block, r.room_type, '
            'r.capacity, r.occupied_count, r.status, '
            'u.username AS assigned_student FROM rooms r '
            'LEFT JOIN users u ON r.assigned_student_id = u.id '
            'WHERE r.assigned_student_id = ? OR r.status = ? '
            'ORDER BY r.block, r.room_number',
            (session['user_id'], 'Available'),
        ).fetchall()
    conn.close()
    return render_template('rooms.html', rooms=room_rows)


@app.route('/rooms/new', methods=['GET', 'POST'])
@login_required
@room_management_required
def new_room():
    conn = get_db()
    students = conn.execute(
        'SELECT id, username FROM users '
        'WHERE role IN (?, ?) ORDER BY username',
        ('student', 'user'),
    ).fetchall()

    if request.method == 'POST':
        values, error = validate_room_form()
        if error:
            flash(error, 'error')
        else:
            occupied_count = (
                1 if values['assigned_student_id'] is not None else 0
            )
            status_value = values['status']
            if status_value != 'Maintenance':
                status_value = (
                    'Full'
                    if occupied_count >= values['capacity']
                    else 'Available'
                )
            try:
                conn.execute(
                    'INSERT INTO rooms '
                    '(room_number, block, room_type, capacity, '
                    'occupied_count, status, assigned_student_id) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?)',
                    (
                        values['room_number'],
                        values['block'],
                        values['room_type'],
                        values['capacity'],
                        occupied_count,
                        status_value,
                        values['assigned_student_id'],
                    ),
                )
                conn.commit()
            except sqlite3.IntegrityError:
                conn.rollback()
                flash('Room number already exists.', 'error')
            else:
                conn.close()
                flash('Room added successfully.', 'success')
                return redirect(url_for('rooms'))

    conn.close()
    return render_template(
        'room_form.html',
        room=None,
        students=students,
        action=url_for('new_room'),
        action_label='Add Room',
    )


@app.route('/rooms/<int:room_id>/edit', methods=['GET', 'POST'])
@login_required
@room_management_required
def edit_room(room_id):
    conn = get_db()
    room = conn.execute(
        'SELECT id, room_number, block, room_type, capacity, '
        'occupied_count, status, assigned_student_id FROM rooms '
        'WHERE id = ?',
        (room_id,),
    ).fetchone()
    if room is None:
        conn.close()
        abort(404)

    students = conn.execute(
        'SELECT id, username FROM users '
        'WHERE role IN (?, ?) ORDER BY username',
        ('student', 'user'),
    ).fetchall()

    if request.method == 'POST':
        values, error = validate_room_form()
        if error:
            flash(error, 'error')
        else:
            occupied_count = room['occupied_count']
            old_assigned = room['assigned_student_id']
            new_assigned = values['assigned_student_id']
            if old_assigned is None and new_assigned is not None:
                occupied_count += 1
            elif old_assigned is not None and new_assigned is None:
                occupied_count = max(0, occupied_count - 1)

            status_value = values['status']
            if status_value != 'Maintenance':
                status_value = (
                    'Full'
                    if occupied_count >= values['capacity']
                    else 'Available'
                )
            try:
                conn.execute(
                    'UPDATE rooms SET room_number = ?, block = ?, '
                    'room_type = ?, capacity = ?, occupied_count = ?, '
                    'status = ?, assigned_student_id = ? WHERE id = ?',
                    (
                        values['room_number'],
                        values['block'],
                        values['room_type'],
                        values['capacity'],
                        occupied_count,
                        status_value,
                        new_assigned,
                        room_id,
                    ),
                )
                conn.commit()
            except sqlite3.IntegrityError:
                conn.rollback()
                flash('Room number already exists.', 'error')
            else:
                conn.close()
                flash('Room updated successfully.', 'success')
                return redirect(url_for('rooms'))

    conn.close()
    return render_template(
        'room_form.html',
        room=room,
        students=students,
        action=url_for('edit_room', room_id=room_id),
        action_label='Save Changes',
    )


@app.route('/rooms/<int:room_id>/delete', methods=['POST'])
@login_required
@room_management_required
def delete_room(room_id):
    conn = get_db()
    room = conn.execute(
        'SELECT id FROM rooms WHERE id = ?',
        (room_id,),
    ).fetchone()
    if room is None:
        conn.close()
        abort(404)
    conn.execute('DELETE FROM rooms WHERE id = ?', (room_id,))
    conn.commit()
    conn.close()
    flash('Room deleted successfully.', 'success')
    return redirect(url_for('rooms'))


@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db()
    role = session.get('role')
    student_like = role in ('user', 'student')

    if student_like:
        assigned_room = conn.execute(
            'SELECT r.room_number, r.block, r.room_type, r.capacity, '
            'r.occupied_count, r.status FROM rooms r '
            'WHERE r.assigned_student_id = ?',
            (session['user_id'],),
        ).fetchone()
        own_complaints = conn.execute(
            'SELECT COUNT(*) AS total, '
            'SUM(CASE WHEN status != ? THEN 1 ELSE 0 END) AS unresolved, '
            'SUM(CASE WHEN priority = ? AND status != ? THEN 1 ELSE 0 END) '
            'AS high_unresolved FROM complaints WHERE student_id = ?',
            ('Resolved', 'High', 'Resolved', session['user_id']),
        ).fetchone()
        metrics = {
            'assigned_room': (
                assigned_room['room_number'] if assigned_room else 'Unassigned'
            ),
            'room_status': (
                assigned_room['status'] if assigned_room else 'N/A'
            ),
            'own_complaints': own_complaints['total'] or 0,
            'open_complaints': own_complaints['unresolved'] or 0,
            'high_unresolved': own_complaints['high_unresolved'] or 0,
        }
        recent = conn.execute(
            'SELECT id, room_number, category, description, priority, '
            'status, created_at FROM complaints '
            'WHERE student_id = ? AND status != ? '
            'ORDER BY created_at DESC, id DESC LIMIT 5',
            (session['user_id'], 'Resolved'),
        ).fetchall()
        occupancy_percent = 0
        occupancy_capacity = 0
        occupancy_count = 0
    else:
        room_metrics = conn.execute(
            'SELECT COUNT(*) AS total_rooms, '
            'SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS available, '
            'SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS full, '
            'SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS maintenance, '
            'COALESCE(SUM(occupied_count), 0) AS occupied_count, '
            'COALESCE(SUM(capacity), 0) AS total_capacity '
            'FROM rooms',
            ('Available', 'Full', 'Maintenance'),
        ).fetchone()
        complaint_metrics = conn.execute(
            'SELECT '
            'SUM(CASE WHEN status != ? THEN 1 ELSE 0 END) AS unresolved, '
            'SUM(CASE WHEN priority = ? AND status != ? THEN 1 ELSE 0 END) '
            'AS high_unresolved FROM complaints',
            ('Resolved', 'High', 'Resolved'),
        ).fetchone()
        metrics = {
            'total_rooms': room_metrics['total_rooms'] or 0,
            'available': room_metrics['available'] or 0,
            'full': room_metrics['full'] or 0,
            'maintenance': room_metrics['maintenance'] or 0,
            'open_complaints': complaint_metrics['unresolved'] or 0,
            'high_unresolved': complaint_metrics['high_unresolved'] or 0,
        }
        occupancy_count = room_metrics['occupied_count'] or 0
        occupancy_capacity = room_metrics['total_capacity'] or 0
        occupancy_percent = (
            (occupancy_count / occupancy_capacity * 100)
            if occupancy_capacity else 0
        )
        recent = conn.execute(
            'SELECT c.id, c.room_number, c.category, c.description, '
            'c.priority, c.status, c.created_at, u.username '
            'FROM complaints c LEFT JOIN users u ON c.student_id = u.id '
            'WHERE c.status != ? '
            'ORDER BY c.created_at DESC, c.id DESC LIMIT 5',
            ('Resolved',),
        ).fetchall()

    conn.close()
    return render_template(
        'dashboard.html',
        student_like=student_like,
        metrics=metrics,
        recent=recent,
        occupancy_percent=round(occupancy_percent, 1),
        occupancy_count=occupancy_count,
        occupancy_capacity=occupancy_capacity,
    )


@app.route('/complaints')
@login_required
def complaints():
    q = request.args.get('q', '').strip()
    category = request.args.get('category', '')
    status_value = request.args.get('status', '')
    priority = request.args.get('priority', '')

    categories = ('Electrical', 'Plumbing', 'Wi-Fi', 'Cleaning', 'Other')
    statuses = ('Open', 'In Progress', 'Resolved')
    priorities = ('High', 'Medium', 'Low')
    if category not in categories:
        category = ''
    if status_value not in statuses:
        status_value = ''
    if priority not in priorities:
        priority = ''

    where_clauses = []
    params = []
    if session.get('role') not in ('admin', 'warden'):
        where_clauses.append('c.student_id = ?')
        params.append(session['user_id'])
    if q:
        where_clauses.append(
            '(c.room_number LIKE ? OR c.description LIKE ?)'
        )
        params.extend((f'%{q}%', f'%{q}%'))
    if category:
        where_clauses.append('c.category = ?')
        params.append(category)
    if status_value:
        where_clauses.append('c.status = ?')
        params.append(status_value)
    if priority:
        where_clauses.append('c.priority = ?')
        params.append(priority)

    sql = (
        'SELECT c.id, c.student_id, c.room_number, c.category, '
        'c.description, c.priority, c.status, c.created_at, '
        'u.username AS student_username FROM complaints c '
        'LEFT JOIN users u ON c.student_id = u.id'
    )
    if where_clauses:
        sql += ' WHERE ' + ' AND '.join(where_clauses)
    sql += ' ORDER BY c.created_at DESC, c.id DESC'

    conn = get_db()
    complaint_rows = conn.execute(sql, params).fetchall()
    conn.close()
    return render_template(
        'complaints.html',
        complaints=complaint_rows,
        q=q,
        category=category,
        status=status_value,
        priority=priority,
        categories=categories,
        statuses=statuses,
        priorities=priorities,
    )


@app.route('/complaints/new', methods=['POST'])
@login_required
def new_complaint():
    if session.get('role') not in ('student', 'user'):
        abort(403)
    values, error = validate_complaint_form()
    if error:
        flash(error, 'error')
        return redirect(url_for('complaints'))

    conn = get_db()
    conn.execute(
        'INSERT INTO complaints '
        '(student_id, room_number, category, description, priority, status) '
        'VALUES (?, ?, ?, ?, ?, ?)',
        (
            session['user_id'],
            values['room_number'],
            values['category'],
            values['description'],
            values['priority'],
            'Open',
        ),
    )
    conn.commit()
    conn.close()
    flash('Complaint submitted successfully.', 'success')
    return redirect(url_for('complaints'))


@app.route('/complaints/<int:complaint_id>/status', methods=['POST'])
@login_required
@room_management_required
def update_complaint_status(complaint_id):
    new_status = request.form.get('status', '')
    conn = get_db()
    complaint = conn.execute(
        'SELECT id, status FROM complaints WHERE id = ?',
        (complaint_id,),
    ).fetchone()
    if complaint is None:
        conn.close()
        abort(404)

    next_status = {
        'Open': 'In Progress',
        'In Progress': 'Resolved',
    }.get(complaint['status'])
    if next_status is None or new_status != next_status:
        conn.close()
        flash('Invalid complaint status transition.', 'error')
        return redirect(url_for('complaints'))

    conn.execute(
        'UPDATE complaints SET status = ? WHERE id = ?',
        (new_status, complaint_id),
    )
    conn.commit()
    conn.close()
    flash('Complaint status updated.', 'success')
    return redirect(url_for('complaints'))


if __name__ == '__main__':
    init_db()
    seed_dummy_data()
    app.run(debug=True)