from datetime import datetime
from database import db


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="Inspector")
    full_name = db.Column(db.String(120), nullable=False, default="Inspector")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ComplianceRule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    label = db.Column(db.String(200), nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, default=True)


class ProductInspection(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_name = db.Column(db.String(200), nullable=False)
    manufacturer_name = db.Column(db.String(200))
    manufacturer_address = db.Column(db.String(300))
    net_quantity = db.Column(db.String(100))
    mrp = db.Column(db.String(100))
    manufacturing_date = db.Column(db.String(100))
    consumer_care = db.Column(db.String(300))
    image_filename = db.Column(db.String(255), nullable=False)
    extracted_text = db.Column(db.Text)
    compliance_status = db.Column(db.String(50), nullable=False)
    compliance_score = db.Column(db.Integer, default=0)
    violation_details = db.Column(db.Text)
    scan_date = db.Column(db.DateTime, default=datetime.utcnow)
    brand = db.Column(db.String(200), nullable=False, default="Not Detected")
    category = db.Column(db.String(100), nullable=False, default="Not Detected")
    package_type = db.Column(db.String(100), nullable=False, default="Not Detected")
    barcode = db.Column(db.String(100), nullable=False, default="Not Detected")
    expiry_date = db.Column(db.String(100), nullable=False, default="Not Detected")
    ingredients = db.Column(db.Text, nullable=False, default="Not Detected")
    detection_confidence = db.Column(db.Integer, nullable=False, default=0)
    image_blurry = db.Column(db.Boolean, nullable=False, default=False)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_name = db.Column(db.String(200), nullable=False, index=True)
    brand = db.Column(db.String(200), nullable=False, default="Not Detected")
    category = db.Column(db.String(100), nullable=False, default="Not Detected")
    barcode = db.Column(db.String(100), nullable=True, unique=True)
    package_size = db.Column(db.String(100), nullable=False, default="Not Detected")
    mrp = db.Column(db.String(100), nullable=False, default="Not Detected")
    image_filename = db.Column(db.String(255), nullable=False, default="")
    date_added = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
