import sqlite3
from pathlib import Path

from flask import current_app, g


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(
            current_app.config['DATABASE'],
            timeout=10,
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db


def close_db(_error=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    schema_path = Path(current_app.root_path) / 'schema.sql'
    db = get_db()
    db.executescript(schema_path.read_text(encoding='utf-8'))
    db.commit()


def seed_dummy_data():
    from werkzeug.security import generate_password_hash

    db = get_db()
    users = [
        ('admin', 'admin@hostel.test', 'admin123', 'admin'),
        ('warden', 'warden@hostel.test', 'warden123', 'warden'),
        ('student1', 'student1@hostel.test', 'student123', 'student'),
        ('student2', 'student2@hostel.test', 'student123', 'student'),
        ('user', 'user@hostel.test', 'user123', 'user'),
    ]
    for username, email, password, role in users:
        db.execute(
            'INSERT OR IGNORE INTO users '
            '(username, email, password_hash, role) VALUES (?, ?, ?, ?)',
            (username, email, generate_password_hash(password), role),
        )

    student1 = db.execute(
        'SELECT id FROM users WHERE username = ?',
        ('student1',),
    ).fetchone()
    student2 = db.execute(
        'SELECT id FROM users WHERE username = ?',
        ('student2',),
    ).fetchone()
    rooms = [
        ('A101', 'A', 'Single', 1, 1, 'Full', student1['id']),
        ('A102', 'A', 'Double', 2, 1, 'Available', student2['id']),
        ('B201', 'B', 'Triple', 3, 0, 'Available', None),
        ('C301', 'C', 'Double', 2, 2, 'Full', None),
        ('C302', 'C', 'Single', 1, 0, 'Maintenance', None),
    ]
    for room in rooms:
        db.execute(
            'INSERT OR IGNORE INTO rooms '
            '(room_number, block, room_type, capacity, occupied_count, '
            'status, assigned_student_id) VALUES (?, ?, ?, ?, ?, ?, ?)',
            room,
        )

    complaints = [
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
    for complaint in complaints:
        exists = db.execute(
            'SELECT id FROM complaints '
            'WHERE student_id = ? AND room_number = ? '
            'AND description = ?',
            (complaint[0], complaint[1], complaint[3]),
        ).fetchone()
        if exists is None:
            db.execute(
                'INSERT INTO complaints '
                '(student_id, room_number, category, description, '
                'priority, status, created_at) '
                'VALUES (?, ?, ?, ?, ?, ?, ?)',
                complaint,
            )
    db.commit()
