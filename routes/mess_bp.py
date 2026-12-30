from datetime import datetime
from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from db import get_db
from utils.decorators import login_required


mess_bp = Blueprint('mess', __name__)
DAYS = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
MEALS = ('Breakfast', 'Lunch', 'Snacks', 'Dinner')


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if session.get('role') != 'admin':
            abort(403)
        return view(*args, **kwargs)
    return wrapped_view


def student_required(view):
    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if session.get('role') not in ('student', 'user'):
            abort(403)
        return view(*args, **kwargs)
    return wrapped_view


def parse_date(value):
    try:
        return datetime.strptime(value, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None


@mess_bp.route('/mess/menu')
@login_required
def view_menu():
    rows = get_db().execute(
        """
        SELECT id, day_of_week, meal_type, menu_items
        FROM mess_menus
        ORDER BY day_of_week, meal_type
        """
    ).fetchall()
    menu = {}
    for row in rows:
        menu.setdefault(row['day_of_week'], {})[row['meal_type']] = row
    return render_template(
        'mess/view_menu.html',
        menu=menu,
        days=DAYS,
        meals=MEALS,
    )


@mess_bp.route('/admin/mess/menu/edit')
@admin_required
def edit_menu():
    rows = get_db().execute(
        """
        SELECT id, day_of_week, meal_type, menu_items, updated_at
        FROM mess_menus
        ORDER BY day_of_week, meal_type
        """
    ).fetchall()
    menu = {
        (row['day_of_week'], row['meal_type']): row
        for row in rows
    }
    return render_template(
        'mess/edit_menu.html',
        menu=menu,
        days=DAYS,
        meals=MEALS,
    )


@mess_bp.route('/admin/mess/menu/update', methods=['POST'])
@admin_required
def update_menu():
    day = request.form.get('day', '')
    meal = request.form.get('meal', '')
    items = request.form.get('menu_items', '').strip()
    if day not in DAYS or meal not in MEALS:
        flash('Invalid day or meal.', 'error')
        return redirect(url_for('mess.edit_menu'))
    if not items:
        flash('Menu items are required.', 'error')
        return redirect(url_for('mess.edit_menu'))

    db = get_db()
    db.execute(
        """
        INSERT INTO mess_menus (day_of_week, meal_type, menu_items)
        VALUES (?, ?, ?)
        ON CONFLICT(day_of_week, meal_type) DO UPDATE SET
            menu_items = excluded.menu_items,
            updated_at = CURRENT_TIMESTAMP
        """,
        (day, meal, items),
    )
    db.commit()
    flash('Menu updated.', 'success')
    return redirect(url_for('mess.edit_menu'))


@mess_bp.route('/mess/rate/<int:menu_id>', methods=['POST'])
@student_required
def rate_menu(menu_id):
    rating_value = request.form.get('rating', '').strip()
    review = request.form.get('review', '').strip()
    date_value = request.form.get('date', '').strip()
    try:
        rating = int(rating_value)
    except ValueError:
        flash('Rating must be an integer between 1 and 5.', 'error')
        return redirect(url_for('mess.view_menu'))
    if rating < 1 or rating > 5:
        flash('Rating must be between 1 and 5.', 'error')
        return redirect(url_for('mess.view_menu'))
    if parse_date(date_value) is None:
        flash('Date must use YYYY-MM-DD.', 'error')
        return redirect(url_for('mess.view_menu'))

    db = get_db()
    menu = db.execute(
        'SELECT id FROM mess_menus WHERE id = ?',
        (menu_id,),
    ).fetchone()
    if menu is None:
        abort(404)
    existing = db.execute(
        """
        SELECT id FROM meal_ratings
        WHERE student_id = ? AND menu_id = ? AND date = ?
        """,
        (session['user_id'], menu_id, date_value),
    ).fetchone()
    if existing is not None:
        flash('You have already rated this meal on that date.', 'error')
        return redirect(url_for('mess.view_menu'))

    db.execute(
        """
        INSERT INTO meal_ratings
        (student_id, menu_id, rating, review, date)
        VALUES (?, ?, ?, ?, ?)
        """,
        (session['user_id'], menu_id, rating, review or None, date_value),
    )
    db.commit()
    flash('Rating submitted.', 'success')
    return redirect(url_for('mess.view_menu'))


@mess_bp.route('/admin/mess/feedback')
@admin_required
def admin_feedback():
    db = get_db()
    ratings = db.execute(
        """
        SELECT r.id, r.rating, r.review, r.date, r.created_at,
               r.menu_id, m.day_of_week, m.meal_type,
               u.username AS student_username
        FROM meal_ratings r
        JOIN mess_menus m ON r.menu_id = m.id
        JOIN users u ON r.student_id = u.id
        ORDER BY r.created_at DESC, r.id DESC
        """
    ).fetchall()
    aggregates = db.execute(
        """
        SELECT r.menu_id, m.day_of_week, m.meal_type,
               COUNT(*) AS rating_count,
               ROUND(AVG(r.rating), 2) AS average_rating
        FROM meal_ratings r
        JOIN mess_menus m ON r.menu_id = m.id
        GROUP BY r.menu_id, m.day_of_week, m.meal_type
        ORDER BY m.day_of_week, m.meal_type
        """
    ).fetchall()
    return render_template(
        'mess/admin_feedback.html',
        ratings=ratings,
        aggregates=aggregates,
    )
