from functools import wraps

from flask import abort, flash, redirect, session, url_for


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access that page.', 'warning')
            return redirect(url_for('auth.login'))
        return view(*args, **kwargs)
    return wrapped_view


def role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in to access that page.', 'warning')
                return redirect(url_for('auth.login'))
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
            return redirect(url_for('auth.login'))
        if session.get('role') not in ('admin', 'warden'):
            abort(403)
        return view(*args, **kwargs)
    return wrapped_view
