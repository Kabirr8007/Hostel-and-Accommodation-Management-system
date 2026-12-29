from flask import Blueprint, render_template, session

from db import get_db
from utils.decorators import login_required


dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/dashboard')
@login_required
def dashboard():
    db = get_db()
    student_like = session.get('role') in ('user', 'student')
    if student_like:
        assigned_room = db.execute(
            'SELECT room_number, block, room_type, capacity, '
            'occupied_count, status FROM rooms '
            'WHERE assigned_student_id = ?',
            (session['user_id'],),
        ).fetchone()
        own = db.execute(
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
            'own_complaints': own['total'] or 0,
            'open_complaints': own['unresolved'] or 0,
            'high_unresolved': own['high_unresolved'] or 0,
        }
        recent = db.execute(
            'SELECT id, room_number, category, description, priority, '
            'status, created_at FROM complaints '
            'WHERE student_id = ? AND status != ? '
            'ORDER BY created_at DESC, id DESC LIMIT 5',
            (session['user_id'], 'Resolved'),
        ).fetchall()
        occupancy_percent = occupancy_count = occupancy_capacity = 0
    else:
        rooms = db.execute(
            'SELECT COUNT(*) AS total_rooms, '
            'SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS available, '
            'SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS full, '
            'SUM(CASE WHEN status = ? THEN 1 ELSE 0 END) AS maintenance, '
            'COALESCE(SUM(occupied_count), 0) AS occupied_count, '
            'COALESCE(SUM(capacity), 0) AS total_capacity FROM rooms',
            ('Available', 'Full', 'Maintenance'),
        ).fetchone()
        complaints = db.execute(
            'SELECT '
            'SUM(CASE WHEN status != ? THEN 1 ELSE 0 END) AS unresolved, '
            'SUM(CASE WHEN priority = ? AND status != ? THEN 1 ELSE 0 END) '
            'AS high_unresolved FROM complaints',
            ('Resolved', 'High', 'Resolved'),
        ).fetchone()
        metrics = {
            'total_rooms': rooms['total_rooms'] or 0,
            'available': rooms['available'] or 0,
            'full': rooms['full'] or 0,
            'maintenance': rooms['maintenance'] or 0,
            'open_complaints': complaints['unresolved'] or 0,
            'high_unresolved': complaints['high_unresolved'] or 0,
        }
        occupancy_count = rooms['occupied_count'] or 0
        occupancy_capacity = rooms['total_capacity'] or 0
        occupancy_percent = (
            occupancy_count / occupancy_capacity * 100
            if occupancy_capacity
            else 0
        )
        recent = db.execute(
            'SELECT c.id, c.room_number, c.category, c.description, '
            'c.priority, c.status, c.created_at, u.username '
            'FROM complaints c LEFT JOIN users u ON c.student_id = u.id '
            'WHERE c.status != ? '
            'ORDER BY c.created_at DESC, c.id DESC LIMIT 5',
            ('Resolved',),
        ).fetchall()
    return render_template(
        'dashboard.html',
        student_like=student_like,
        metrics=metrics,
        recent=recent,
        occupancy_percent=round(occupancy_percent, 1),
        occupancy_count=occupancy_count,
        occupancy_capacity=occupancy_capacity,
    )
