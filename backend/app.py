from flask import Flask, jsonify
from flask_cors import CORS
from sqlalchemy import text

from config import Config
from database import engine

from routes.admin_routes import admin_bp
from routes.ai_routes import ai_bp
from routes.alert_routes import alert_bp
from routes.auth_routes import auth_bp
from routes.block_routes import block_bp
from routes.contact_routes import contact_bp
from routes.district_routes import district_bp
from routes.gemini_routes import gemini_bp
from routes.gis_routes import gis_bp
from routes.gp_routes import gp_bp
from routes.report_routes import report_bp
from routes.sathi_routes import sathi_bp
from routes.village_routes import village_bp
from routes.weather_routes import weather_bp


def create_app() -> Flask:
    flask_app = Flask(__name__)

    # Support Unicode and Odia characters in JSON responses
    flask_app.json.ensure_ascii = False
    flask_app.config.from_object(Config)

    CORS(
        flask_app,
        resources={
            r"/api/*": {
                "origins": Config.CORS_ORIGINS,
                "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                "allow_headers": ["Content-Type", "Authorization"],
            }
        },
    )

    # Security response headers
    @flask_app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    # Register all modular blueprints
    flask_app.register_blueprint(auth_bp)
    flask_app.register_blueprint(district_bp)
    flask_app.register_blueprint(block_bp)
    flask_app.register_blueprint(gp_bp)
    flask_app.register_blueprint(village_bp)
    flask_app.register_blueprint(gis_bp)
    flask_app.register_blueprint(weather_bp)
    flask_app.register_blueprint(alert_bp)
    flask_app.register_blueprint(ai_bp)
    flask_app.register_blueprint(sathi_bp)
    flask_app.register_blueprint(gemini_bp)
    flask_app.register_blueprint(report_bp)
    flask_app.register_blueprint(admin_bp)
    flask_app.register_blueprint(contact_bp)

    @flask_app.route("/", methods=["GET"])
    def home():
        return jsonify({
            "status": "success",
            "message": "Krushi Samruddhi Odisha AI Backend is running",
            "version": "2.0.0",
        })

    @flask_app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "healthy",
            "service": "Krushi Samruddhi Odisha AI API",
            "version": "2.0.0",
        })

    @flask_app.route("/api/database-test", methods=["GET"])
    def database_test():
        try:
            with engine.connect() as connection:
                result = connection.execute(text("SELECT DATABASE() AS database_name"))
                row = result.mappings().first()
            return jsonify({
                "status": "success",
                "message": "MySQL database connection successful",
                "database": row["database_name"] if row else None,
            })
        except Exception:
            flask_app.logger.exception("MySQL database connection failed")
            return jsonify({
                "status": "error",
                "message": "MySQL database connection failed. Check backend configuration.",
            }), 500

    @flask_app.errorhandler(413)
    def request_entity_too_large(_err):
        return jsonify({
            "status": "error",
            "message": f"Uploaded file exceeds maximum allowed size ({Config.MAX_UPLOAD_MB} MB).",
        }), 413

    @flask_app.errorhandler(404)
    def endpoint_not_found(_err):
        return jsonify({
            "status": "error",
            "message": "Requested API endpoint does not exist.",
        }), 404

    @flask_app.errorhandler(500)
    def internal_server_error(_err):
        return jsonify({
            "status": "error",
            "message": "An unexpected internal server error occurred.",
        }), 500

    return flask_app


app = create_app()

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(Config.FLASK_PORT) if hasattr(Config, "FLASK_PORT") else 5000,
        debug=False,
    )
