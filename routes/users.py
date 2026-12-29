import sqlite3

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from db import get_db
from utils.decorators import login_required, role_required
from werkzeug.security import check_password_hash, generate_password_hash


users_bp = Blueprint('users', __name__)


@users_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user_id = session['user_id']
    db = get_db()
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        if not username or not email:
            flash('Username and email are required.', 'error')
        else:
            existing = db.execute(
                'SELECT id FROM users WHERE id != ? AND '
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
                    user = db.execute(
                        'SELECT password_hash FROM users WHERE id = ?',
                        (user_id,),
                    ).fetchone()
                    if (
                        change_password
                        and not check_password_hash(
                            user['password_hash'], current_password
                        )
                    ):
                        flash('Current password is incorrect.', 'error')
                    else:
                        try:
                            password_hash = (
                                generate_password_hash(new_password)
                                if change_password
                                else user['password_hash']
                            )
                            db.execute(
                                'UPDATE users SET username = ?, email = ?, '
                                'password_hash = ? WHERE id = ?',
                                (username, email, password_hash, user_id),
                            )
                            db.commit()
                        except sqlite3.IntegrityError:
                            db.rollback()
                            flash('Username or email is already in use.', 'error')
                        else:
                            session['username'] = username
                            flash('Profile updated successfully.', 'success')
                            return redirect(url_for('users.profile'))

    user = db.execute(
        'SELECT id, username, email, role FROM users WHERE id = ?',
        (user_id,),
    ).fetchone()
    if user is None:
        abort(404)
    return render_template('profile.html', user=user)


@users_bp.route('/admin/users')
@role_required('admin')
def admin_users():
    users = get_db().execute(
        'SELECT id, username, email, role FROM users ORDER BY id'
    ).fetchall()
    return render_template('admin_users.html', users=users)


@users_bp.route('/admin/users/<int:user_id>/role', methods=['POST'])
@role_required('admin')
def update_user_role(user_id):
    role = request.form.get('role', '')
    if role not in ('user', 'admin', 'student', 'warden'):
        flash('Invalid role selected.', 'error')
        return redirect(url_for('users.admin_users'))
    if user_id == session['user_id'] and role != 'admin':
        flash('You cannot remove your own admin role.', 'error')
        return redirect(url_for('users.admin_users'))
    db = get_db()
    user = db.execute(
        'SELECT id FROM users WHERE id = ?',
        (user_id,),
    ).fetchone()
    if user is None:
        abort(404)
    db.execute(
        'UPDATE users SET role = ? WHERE id = ?',
        (role, user_id),
    )
    db.commit()
    flash('User role updated successfully.', 'success')
    return redirect(url_for('users.admin_users'))
