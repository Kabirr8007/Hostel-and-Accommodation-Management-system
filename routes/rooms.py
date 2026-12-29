import sqlite3

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from db import get_db
from utils.decorators import login_required, room_management_required


rooms_bp = Blueprint('rooms', __name__)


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
        student = get_db().execute(
            'SELECT id FROM users WHERE id = ? AND role IN (?, ?)',
            (assigned_student_id, 'student', 'user'),
        ).fetchone()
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


@rooms_bp.route('/rooms')
@login_required
def rooms():
    db = get_db()
    if session.get('role') in ('admin', 'warden'):
        rows = db.execute(
            'SELECT r.id, r.room_number, r.block, r.room_type, '
            'r.capacity, r.occupied_count, r.status, '
            'u.username AS assigned_student FROM rooms r '
            'LEFT JOIN users u ON r.assigned_student_id = u.id '
            'ORDER BY r.block, r.room_number'
        ).fetchall()
    else:
        rows = db.execute(
            'SELECT r.id, r.room_number, r.block, r.room_type, '
            'r.capacity, r.occupied_count, r.status, '
            'u.username AS assigned_student FROM rooms r '
            'LEFT JOIN users u ON r.assigned_student_id = u.id '
            'WHERE r.assigned_student_id = ? OR r.status = ? '
            'ORDER BY r.block, r.room_number',
            (session['user_id'], 'Available'),
        ).fetchall()
    return render_template('rooms.html', rooms=rows)


@rooms_bp.route('/rooms/new', methods=['GET', 'POST'])
@login_required
@room_management_required
def new_room():
    db = get_db()
    students = db.execute(
        'SELECT id, username FROM users '
        'WHERE role IN (?, ?) ORDER BY username',
        ('student', 'user'),
    ).fetchall()
    if request.method == 'POST':
        values, error = validate_room_form()
        if error:
            abort(400, description=error)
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
                db.execute(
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
                db.commit()
            except sqlite3.IntegrityError:
                db.rollback()
                flash('Room number already exists.', 'error')
            else:
                flash('Room added successfully.', 'success')
                return redirect(url_for('rooms.rooms'))
    return render_template(
        'room_form.html',
        room=None,
        students=students,
        action=url_for('rooms.new_room'),
        action_label='Add Room',
    )


@rooms_bp.route('/rooms/<int:room_id>/edit', methods=['GET', 'POST'])
@login_required
@room_management_required
def edit_room(room_id):
    db = get_db()
    room = db.execute(
        'SELECT id, room_number, block, room_type, capacity, '
        'occupied_count, status, assigned_student_id FROM rooms '
        'WHERE id = ?',
        (room_id,),
    ).fetchone()
    if room is None:
        abort(404)
    students = db.execute(
        'SELECT id, username FROM users '
        'WHERE role IN (?, ?) ORDER BY username',
        ('student', 'user'),
    ).fetchall()
    if request.method == 'POST':
        values, error = validate_room_form()
        if error:
            abort(400, description=error)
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
                db.execute(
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
                db.commit()
            except sqlite3.IntegrityError:
                db.rollback()
                flash('Room number already exists.', 'error')
            else:
                flash('Room updated successfully.', 'success')
                return redirect(url_for('rooms.rooms'))
    return render_template(
        'room_form.html',
        room=room,
        students=students,
        action=url_for('rooms.edit_room', room_id=room_id),
        action_label='Save Changes',
    )


@rooms_bp.route('/rooms/<int:room_id>/delete', methods=['POST'])
@login_required
@room_management_required
def delete_room(room_id):
    db = get_db()
    room = db.execute(
        'SELECT id FROM rooms WHERE id = ?',
        (room_id,),
    ).fetchone()
    if room is None:
        abort(404)
    db.execute('DELETE FROM rooms WHERE id = ?', (room_id,))
    db.commit()
    flash('Room deleted successfully.', 'success')
    return redirect(url_for('rooms.rooms'))
