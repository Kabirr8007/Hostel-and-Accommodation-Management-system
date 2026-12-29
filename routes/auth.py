import sqlite3

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db


auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['GET', 'POST'])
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
            db = get_db()
            existing = db.execute(
                'SELECT id FROM users '
                'WHERE lower(username) = lower(?) OR lower(email) = lower(?)',
                (username, email),
            ).fetchone()
            if existing:
                flash('Username or email is already registered.', 'error')
            else:
                try:
                    db.execute(
                        'INSERT INTO users '
                        '(username, email, password_hash, role) '
                        'VALUES (?, ?, ?, ?)',
                        (username, email, generate_password_hash(password), 'user'),
                    )
                    db.commit()
                except sqlite3.IntegrityError:
                    db.rollback()
                    flash('Username or email is already registered.', 'error')
                else:
                    flash('Registration successful. Please log in.', 'success')
                    return redirect(url_for('auth.login'))
    return render_template('register.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form.get('identifier', '').strip()
        password = request.form.get('password', '')
        if not identifier or not password:
            flash('Email/username and password are required.', 'error')
        else:
            db = get_db()
            user = db.execute(
                'SELECT id, username, email, password_hash, role FROM users '
                'WHERE lower(email) = ? OR username = ?',
                (identifier.lower(), identifier),
            ).fetchone()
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


@auth_bp.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('auth.login'))
