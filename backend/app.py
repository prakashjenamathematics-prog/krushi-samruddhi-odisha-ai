import gzip

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from config import Config
from database import db, mongo_client
from project_paths import FRONTEND_DIST_DIR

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

    # Security response headers & automatic Gzip compression for API payloads
    @flask_app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        if not Config.ALLOW_IFRAME_EMBED:
            response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        accept_enc = request.headers.get("Accept-Encoding", "")
        if (
            "gzip" in accept_enc.lower()
            and not response.direct_passthrough
            and response.status_code == 200
            and "Content-Encoding" not in response.headers
            and (response.mimetype in ("application/json", "text/plain", "text/csv", "application/geo+json"))
        ):
            body = response.get_data()
            if len(body) >= 1024:
                compressed = gzip.compress(body, compresslevel=6)
                response.set_data(compressed)
                response.headers["Content-Encoding"] = "gzip"
                response.headers["Content-Length"] = str(len(compressed))
                response.vary.add("Accept-Encoding")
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
        if Config.SERVE_FRONTEND and (FRONTEND_DIST_DIR / "index.html").is_file():
            return send_from_directory(str(FRONTEND_DIST_DIR), "index.html")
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
            mongo_client.admin.command("ping")
            return jsonify({
                "status": "success",
                "message": "MongoDB Atlas database connection successful",
                "engine": "MongoDB Atlas",
                "database": db.name,
            })
        except Exception:
            flask_app.logger.exception("MongoDB Atlas database connection failed")
            return jsonify({
                "status": "error",
                "message": "MongoDB Atlas database connection failed. Check MONGODB_URI configuration.",
            }), 500

    @flask_app.route("/<path:asset_path>", methods=["GET"])
    def serve_spa_or_asset(asset_path: str):
        if asset_path.startswith("api/") or asset_path == "api":
            return jsonify({
                "status": "error",
                "message": "Requested API endpoint does not exist.",
            }), 404
        if Config.SERVE_FRONTEND and (FRONTEND_DIST_DIR / "index.html").is_file():
            candidate = (FRONTEND_DIST_DIR / asset_path).resolve()
            dist_root = FRONTEND_DIST_DIR.resolve()
            if str(candidate).startswith(str(dist_root)) and candidate.is_file():
                return send_from_directory(str(FRONTEND_DIST_DIR), asset_path)
            return send_from_directory(str(FRONTEND_DIST_DIR), "index.html")
        return jsonify({
            "status": "error",
            "message": "Requested API endpoint does not exist.",
        }), 404

    @flask_app.errorhandler(413)
    def request_entity_too_large(_err):
        return jsonify({
            "status": "error",
            "message": f"Uploaded file exceeds maximum allowed size ({Config.MAX_UPLOAD_MB} MB).",
        }), 413

    @flask_app.errorhandler(404)
    def endpoint_not_found(_err):
        if (
            Config.SERVE_FRONTEND
            and not request.path.startswith("/api")
            and (FRONTEND_DIST_DIR / "index.html").is_file()
        ):
            return send_from_directory(str(FRONTEND_DIST_DIR), "index.html")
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
