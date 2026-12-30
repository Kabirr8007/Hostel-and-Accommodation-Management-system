from datetime import datetime
from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from db import get_db
from utils.decorators import login_required


leave_bp = Blueprint('leave', __name__)


def parse_date(value):
    try:
        return datetime.strptime(value, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None


def student_required(view):
    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if session.get('role') not in ('student', 'user'):
            abort(403)
        return view(*args, **kwargs)
    return wrapped_view


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if session.get('role') != 'admin':
            abort(403)
        return view(*args, **kwargs)
    return wrapped_view


@leave_bp.route('/leave/submit', methods=['GET', 'POST'])
@student_required
def submit_leave():
    if request.method == 'POST':
        from_date_str = request.form.get('from_date', '').strip()
        to_date_str = request.form.get('to_date', '').strip()
        reason = request.form.get('reason', '').strip()
        if not from_date_str or not to_date_str or not reason:
            flash('All fields are required.', 'error')
            return redirect(url_for('leave.submit_leave'))

        from_date = parse_date(from_date_str)
        to_date = parse_date(to_date_str)
        if from_date is None or to_date is None:
            flash('Invalid date format. Use YYYY-MM-DD.', 'error')
            return redirect(url_for('leave.submit_leave'))
        today = datetime.now().date()
        if from_date < today:
            flash('From date cannot be in the past.', 'error')
            return redirect(url_for('leave.submit_leave'))
        if to_date < from_date:
            flash('To date must be on or after from date.', 'error')
            return redirect(url_for('leave.submit_leave'))

        db = get_db()
        overlap = db.execute(
            """
            SELECT id FROM leave_requests
            WHERE student_id = ? AND status IN ('Pending', 'Approved')
              AND ? <= to_date AND ? >= from_date
            """,
            (session['user_id'], from_date_str, to_date_str),
        ).fetchone()
        if overlap is not None:
            flash('You have an overlapping leave request.', 'error')
            return redirect(url_for('leave.submit_leave'))

        db.execute(
            """
            INSERT INTO leave_requests
            (student_id, from_date, to_date, reason, status)
            VALUES (?, ?, ?, ?, 'Pending')
            """,
            (session['user_id'], from_date_str, to_date_str, reason),
        )
        db.commit()
        flash('Leave request submitted.', 'success')
        return redirect(url_for('leave.student_requests'))
    return render_template('leave/submit_leave.html')


@leave_bp.route('/leave/my-requests')
@student_required
def student_requests():
    rows = get_db().execute(
        """
        SELECT id, from_date, to_date, reason, status, admin_remarks,
               created_at
        FROM leave_requests
        WHERE student_id = ?
        ORDER BY created_at DESC, id DESC
        """,
        (session['user_id'],),
    ).fetchall()
    return render_template('leave/student_requests.html', requests=rows)


@leave_bp.route('/admin/leave/requests')
@admin_required
def admin_leave_requests():
    rows = get_db().execute(
        """
        SELECT l.id, l.student_id, l.from_date, l.to_date, l.reason,
               l.status, l.admin_remarks, l.created_at,
               u.username AS student_username
        FROM leave_requests l
        JOIN users u ON l.student_id = u.id
        ORDER BY l.created_at DESC, l.id DESC
        """
    ).fetchall()
    return render_template('leave/admin_leave_panel.html', requests=rows)


@leave_bp.route('/admin/leave/<int:req_id>/update', methods=['POST'])
@admin_required
def update_request(req_id):
    action = request.form.get('action', '')
    if action not in ('approve', 'reject'):
        flash('Invalid action.', 'error')
        return redirect(url_for('leave.admin_leave_requests'))

    db = get_db()
    leave_request = db.execute(
        'SELECT id, status FROM leave_requests WHERE id = ?',
        (req_id,),
    ).fetchone()
    if leave_request is None:
        abort(404)
    if leave_request['status'] != 'Pending':
        flash('Request already processed.', 'error')
        return redirect(url_for('leave.admin_leave_requests'))

    new_status = 'Approved' if action == 'approve' else 'Rejected'
    remarks = request.form.get('admin_remarks', '').strip() or None
    db.execute(
        """
        UPDATE leave_requests
        SET status = ?, admin_remarks = ?
        WHERE id = ? AND status = 'Pending'
        """,
        (new_status, remarks, req_id),
    )
    db.commit()
    flash(f'Request {new_status.lower()}.', 'success')
    return redirect(url_for('leave.admin_leave_requests'))
