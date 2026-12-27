from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from config import Config
from routes.health import health_bp


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    CORS(
        app,
        resources={r"/api/*": {"origins": app.config["FRONTEND_ORIGINS"]}},
        supports_credentials=True,
    )
    app.register_blueprint(health_bp)
    from routes.auth import auth_bp
    from routes.analytics import analytics_bp
    from routes.business_intelligence import business_intelligence_bp
    from routes.dashboard import dashboard_bp
    from routes.datasets import datasets_bp
    from routes.feedback import feedback_bp
    from routes.notifications import notifications_bp
    from routes.predictions import predictions_bp
    from routes.shipments import shipments_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(business_intelligence_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(datasets_bp)
    app.register_blueprint(feedback_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(predictions_bp)
    app.register_blueprint(shipments_bp)

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        return jsonify({
            "error": {
                "code": error.code,
                "message": error.description,
            },
        }), error.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        app.logger.exception("Unhandled API error", exc_info=error)
        return jsonify({
            "error": {
                "code": 500,
                "message": "Internal server error",
            },
        }), 500

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=app.config["HOST"],
        port=app.config["PORT"],
        debug=app.config["DEBUG"],
    )
