import os
from pathlib import Path

from flask import Flask, render_template

from db import close_db, init_db, seed_dummy_data
from routes.auth import auth_bp
from routes.complaints import complaints_bp
from routes.dashboard import dashboard_bp
from routes.leave_bp import leave_bp
from routes.mess_bp import mess_bp
from routes.rooms import rooms_bp
from routes.users import users_bp


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.getenv('SECRET_KEY', 'fallback-dev-key'),
        DATABASE=str(Path(app.root_path) / 'database.db'),
    )
    if test_config:
        app.config.update(test_config)

    app.teardown_appcontext(close_db)

    app.register_blueprint(auth_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(rooms_bp)
    app.register_blueprint(complaints_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(leave_bp)
    app.register_blueprint(mess_bp)

    @app.route('/')
    def home():
        return render_template('index.html')

    @app.errorhandler(400)
    def bad_request(error):
        return render_template(
            'error.html',
            code=400,
            message=error.description or 'Bad request.',
        ), 400

    @app.errorhandler(401)
    def unauthorized(error):
        return render_template(
            'error.html',
            code=401,
            message=error.description or 'Authentication required.',
        ), 401

    @app.errorhandler(403)
    def forbidden(error):
        return render_template(
            'error.html',
            code=403,
            message=error.description or (
                'You do not have permission to access this resource.'
            ),
        ), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template(
            'error.html',
            code=404,
            message=error.description or 'The requested resource was not found.',
        ), 404

    with app.app_context():
        init_db()
    return app


app = create_app()


if __name__ == '__main__':
    with app.app_context():
        seed_dummy_data()
    app.run(debug=True)
