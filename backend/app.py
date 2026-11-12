"""Examination Management Portal - Flask entry point.

Run:  python app.py      ->  http://localhost:5000
"""
import os
from flask import Flask, jsonify, send_from_directory
import config
import db as dbm
from utils import ApiError

FRONTEND = os.path.abspath(os.path.join(config.BASE_DIR, "..", "frontend"))


def create_app():
    app = Flask(__name__, static_folder=None)
    app.config.update(SECRET_KEY=config.SECRET_KEY)
    for d in (config.EXPORT_DIR, config.REPORT_DIR, config.OUTBOX_DIR):
        os.makedirs(d, exist_ok=True)
    dbm.init_db()  # creates tables + the single admin programmatically
    app.teardown_appcontext(dbm.close_db)

    from routes.auth_routes import bp as auth_bp
    from routes.admin_routes import bp as admin_bp
    from routes.examiner_routes import bp as examiner_bp
    from routes.student_routes import bp as student_bp
    from routes.public_routes import bp as public_bp
    for bp in (auth_bp, admin_bp, examiner_bp, student_bp, public_bp):
        app.register_blueprint(bp)

    @app.errorhandler(ApiError)
    def api_error(e):
        return jsonify({"error": e.message}), e.status

    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(Exception)
    def crash(e):
        from werkzeug.exceptions import HTTPException
        if isinstance(e, HTTPException):
            return jsonify({"error": e.description}), e.code
        app.logger.exception(e)
        if "UNIQUE constraint" in str(e):
            return jsonify({"error": "That record already exists"}), 409
        return jsonify({"error": "Something went wrong on the server"}), 500

    # Frontend entry point (Vue via CDN, plain static files)
    @app.get("/")
    def index():
        return send_from_directory(FRONTEND, "index.html")

    # PWA files must be served from the site root so the service worker can control every page
    @app.get("/manifest.webmanifest")
    def manifest():
        return send_from_directory(FRONTEND, "manifest.webmanifest", mimetype="application/manifest+json")

    @app.get("/sw.js")
    def service_worker():
        resp = send_from_directory(FRONTEND, "sw.js", mimetype="text/javascript")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.get("/icons/<path:name>")
    def icons(name):
        return send_from_directory(os.path.join(FRONTEND, "icons"), name)

    @app.get("/src/<path:path>")
    def src(path):
        return send_from_directory(os.path.join(FRONTEND, "src"), path)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000, use_reloader=False)
