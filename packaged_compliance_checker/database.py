from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

def init_db(app):
    app.config.setdefault("SQLALCHEMY_DATABASE_URI", "sqlite:///compliance.db")
    db.init_app(app)
