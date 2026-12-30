from datetime import date, timedelta

import pytest

from app import create_app
from db import get_db


@pytest.fixture
def app(tmp_path):
    database = tmp_path / 'test.db'
    app = create_app({
        'TESTING': True,
        'DATABASE': str(database),
    })
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO users (username, email, password_hash, role) "
            "VALUES ('student', 'student@test.local', 'x', 'student')"
        )
        db.execute(
            "INSERT INTO users (username, email, password_hash, role) "
            "VALUES ('admin', 'admin@test.local', 'x', 'admin')"
        )
        db.commit()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, user_id, role):
    with client.session_transaction() as session:
        session['user_id'] = user_id
        session['username'] = role
        session['role'] = role


def test_student_can_submit_leave_request(client):
    login(client, 1, 'student')
    from_date = (date.today() + timedelta(days=1)).isoformat()
    to_date = (date.today() + timedelta(days=2)).isoformat()
    response = client.post(
        '/leave/submit',
        data={
            'from_date': from_date,
            'to_date': to_date,
            'reason': 'Family function',
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b'Leave request submitted.' in response.data
    with client.application.app_context():
        row = get_db().execute(
            "SELECT status, reason FROM leave_requests WHERE student_id = 1"
        ).fetchone()
    assert row['status'] == 'Pending'
    assert row['reason'] == 'Family function'


def test_leave_rejects_past_from_date(client):
    login(client, 1, 'student')
    past = (date.today() - timedelta(days=1)).isoformat()
    future = (date.today() + timedelta(days=1)).isoformat()
    response = client.post(
        '/leave/submit',
        data={'from_date': past, 'to_date': future, 'reason': 'x'},
        follow_redirects=True,
    )
    assert b'From date cannot be in the past.' in response.data


def test_leave_detects_overlapping_request(client):
    login(client, 1, 'student')
    with client.application.app_context():
        db = get_db()
        db.execute(
            """
            INSERT INTO leave_requests
            (student_id, from_date, to_date, reason, status)
            VALUES (1, '2099-01-01', '2099-01-05', 'first', 'Pending')
            """
        )
        db.commit()
    response = client.post(
        '/leave/submit',
        data={
            'from_date': '2099-01-03',
            'to_date': '2099-01-07',
            'reason': 'second',
        },
        follow_redirects=True,
    )
    assert b'You have an overlapping leave request.' in response.data


def test_admin_can_approve_leave_request(client):
    login(client, 2, 'admin')
    with client.application.app_context():
        db = get_db()
        db.execute(
            """
            INSERT INTO leave_requests
            (student_id, from_date, to_date, reason, status)
            VALUES (1, '2099-01-01', '2099-01-02', 'test', 'Pending')
            """
        )
        db.commit()
    response = client.post(
        '/admin/leave/1/update',
        data={'action': 'approve', 'admin_remarks': 'Approved'},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b'Request approved.' in response.data
    with client.application.app_context():
        row = get_db().execute(
            "SELECT status, admin_remarks FROM leave_requests WHERE id = 1"
        ).fetchone()
    assert row['status'] == 'Approved'
    assert row['admin_remarks'] == 'Approved'


def test_admin_can_update_menu_and_student_can_rate(client):
    login(client, 2, 'admin')
    response = client.post(
        '/admin/mess/menu/update',
        data={
            'day': 'Monday',
            'meal': 'Breakfast',
            'menu_items': 'Oats and tea',
        },
        follow_redirects=True,
    )
    assert b'Menu updated.' in response.data

    login(client, 1, 'student')
    response = client.post(
        '/mess/rate/1',
        data={'rating': '5', 'review': 'Excellent', 'date': '2099-01-01'},
        follow_redirects=True,
    )
    assert b'Rating submitted.' in response.data
    with client.application.app_context():
        row = get_db().execute(
            "SELECT rating, review FROM meal_ratings WHERE menu_id = 1"
        ).fetchone()
    assert row['rating'] == 5
    assert row['review'] == 'Excellent'


def test_duplicate_rating_is_rejected(client):
    login(client, 2, 'admin')
    client.post(
        '/admin/mess/menu/update',
        data={
            'day': 'Tuesday',
            'meal': 'Lunch',
            'menu_items': 'Rice',
        },
    )
    login(client, 1, 'student')
    client.post(
        '/mess/rate/1',
        data={'rating': '4', 'date': '2099-01-02'},
    )
    response = client.post(
        '/mess/rate/1',
        data={'rating': '2', 'date': '2099-01-02'},
        follow_redirects=True,
    )
    assert b'You have already rated this meal on that date.' in response.data


def test_student_cannot_access_admin_leave_panel(client):
    login(client, 1, 'student')
    response = client.get('/admin/leave/requests')
    assert response.status_code == 403
