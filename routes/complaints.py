from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from db import get_db
from utils.decorators import login_required, room_management_required


complaints_bp = Blueprint('complaints', __name__)


def validate_complaint_form():
    room_number = request.form.get('room_number', '').strip()
    category = request.form.get('category', '')
    description = request.form.get('description', '').strip()
    priority = request.form.get('priority', '')
    if not room_number:
        return None, 'Room number is required.'
    if category not in ('Electrical', 'Plumbing', 'Wi-Fi', 'Cleaning', 'Other'):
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


@complaints_bp.route('/complaints')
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

    clauses = []
    params = []
    if session.get('role') not in ('admin', 'warden'):
        clauses.append('c.student_id = ?')
        params.append(session['user_id'])
    if q:
        clauses.append('(c.room_number LIKE ? OR c.description LIKE ?)')
        params.extend((f'%{q}%', f'%{q}%'))
    if category:
        clauses.append('c.category = ?')
        params.append(category)
    if status_value:
        clauses.append('c.status = ?')
        params.append(status_value)
    if priority:
        clauses.append('c.priority = ?')
        params.append(priority)

    sql = (
        'SELECT c.id, c.student_id, c.room_number, c.category, '
        'c.description, c.priority, c.status, c.created_at, '
        'u.username AS student_username FROM complaints c '
        'LEFT JOIN users u ON c.student_id = u.id'
    )
    if clauses:
        sql += ' WHERE ' + ' AND '.join(clauses)
    sql += ' ORDER BY c.created_at DESC, c.id DESC'
    rows = get_db().execute(sql, params).fetchall()
    return render_template(
        'complaints.html',
        complaints=rows,
        q=q,
        category=category,
        status=status_value,
        priority=priority,
        categories=categories,
        statuses=statuses,
        priorities=priorities,
    )


@complaints_bp.route('/complaints/new', methods=['POST'])
@login_required
def new_complaint():
    if session.get('role') not in ('student', 'user'):
        abort(403)
    values, error = validate_complaint_form()
    if error:
        abort(400, description=error)
    db = get_db()
    db.execute(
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
    db.commit()
    flash('Complaint submitted successfully.', 'success')
    return redirect(url_for('complaints.complaints'))


@complaints_bp.route('/complaints/<int:complaint_id>/status', methods=['POST'])
@login_required
@room_management_required
def update_complaint_status(complaint_id):
    new_status = request.form.get('status', '')
    db = get_db()
    complaint = db.execute(
        'SELECT id, status FROM complaints WHERE id = ?',
        (complaint_id,),
    ).fetchone()
    if complaint is None:
        abort(404)
    next_status = {
        'Open': 'In Progress',
        'In Progress': 'Resolved',
    }.get(complaint['status'])
    if next_status is None or new_status != next_status:
        flash('Invalid complaint status transition.', 'error')
        return redirect(url_for('complaints.complaints'))
    db.execute(
        'UPDATE complaints SET status = ? WHERE id = ?',
        (new_status, complaint_id),
    )
    db.commit()
    flash('Complaint status updated.', 'success')
    return redirect(url_for('complaints.complaints'))
