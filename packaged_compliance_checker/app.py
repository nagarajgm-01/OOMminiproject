import json
import os
from functools import wraps

from flask import Flask, redirect, render_template, request, session, url_for, flash, send_from_directory
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import or_

from config import Config
from database import db, init_db
from models import User, Product, ProductInspection, ComplianceRule
from image_processor import validate_image, preprocess_image, image_is_blurry
from ocr_engine import extract_text_from_image, extract_declarations
from compliance_checker import check_compliance
from product_recognition import NOT_DETECTED, decode_barcode, detect_product_details


app = Flask(__name__)
app.config.from_object(Config)
init_db(app)
app.jinja_env.filters["fromjson"] = json.loads

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(app.config["REPORT_FOLDER"], exist_ok=True)
os.makedirs(os.path.join(app.root_path, "database"), exist_ok=True)


with app.app_context():
    db.create_all()
    # Add columns safely for databases created by the earlier prototype.
    columns = db.session.execute(db.text("PRAGMA table_info(user)")).fetchall()
    column_names = {column[1] for column in columns}
    if "role" not in column_names:
        db.session.execute(db.text("ALTER TABLE user ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'Inspector'"))
    if "full_name" not in column_names:
        db.session.execute(db.text("ALTER TABLE user ADD COLUMN full_name VARCHAR(120) NOT NULL DEFAULT 'Inspector'"))
    if "created_at" not in column_names:
        db.session.execute(db.text("ALTER TABLE user ADD COLUMN created_at DATETIME"))
    db.session.commit()

    inspection_columns = {
        column[1]
        for column in db.session.execute(db.text("PRAGMA table_info(product_inspection)")).fetchall()
    }
    inspection_migrations = {
        "brand": "VARCHAR(200) NOT NULL DEFAULT 'Not Detected'",
        "category": "VARCHAR(100) NOT NULL DEFAULT 'Not Detected'",
        "package_type": "VARCHAR(100) NOT NULL DEFAULT 'Not Detected'",
        "barcode": "VARCHAR(100) NOT NULL DEFAULT 'Not Detected'",
        "expiry_date": "VARCHAR(100) NOT NULL DEFAULT 'Not Detected'",
        "ingredients": "TEXT NOT NULL DEFAULT 'Not Detected'",
        "detection_confidence": "INTEGER NOT NULL DEFAULT 0",
        "image_blurry": "BOOLEAN NOT NULL DEFAULT 0",
    }
    for column_name, column_definition in inspection_migrations.items():
        if column_name not in inspection_columns:
            db.session.execute(db.text(
                f"ALTER TABLE product_inspection ADD COLUMN {column_name} {column_definition}"
            ))
    db.session.commit()

    if not User.query.filter_by(username="admin").first():
        db.session.add(User(
            username="admin",
            password=generate_password_hash("admin123"),
            role="Administrator",
            full_name="System Administrator",
        ))
        db.session.commit()
    else:
        admin = User.query.filter_by(username="admin").first()
        changed = False
        if admin.role != "Administrator":
            admin.role = "Administrator"
            changed = True
        if not admin.password.startswith(("scrypt:", "pbkdf2:", "argon2:", "bcrypt:", "md5$")):
            admin.password = generate_password_hash(admin.password)
            changed = True
        if changed:
            db.session.commit()

    default_rules = [
        ("manufacturer_name", "Manufacturer / Packer / Importer Name"),
        ("manufacturer_address", "Manufacturer / Packer Address"),
        ("net_quantity", "Net Quantity"),
        ("mrp", "MRP"),
        ("manufacturing_date", "Manufacturing / Packing Date"),
        ("consumer_care", "Consumer Care Details"),
    ]
    for key, label in default_rules:
        if not ComplianceRule.query.filter_by(key=key).first():
            db.session.add(ComplianceRule(key=key, label=label, enabled=True))
    db.session.commit()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        if session.get("role") != "Administrator":
            flash("Administrator access required.", "danger")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)
    return wrapped


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in app.config["ALLOWED_EXTENSIONS"]


@app.route("/")
def index():
    return redirect(url_for("dashboard" if session.get("logged_in") else "login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        password_valid = False
        if user:
            if user.password.startswith(("scrypt:", "pbkdf2:", "argon2:", "bcrypt:", "md5$")):
                password_valid = check_password_hash(user.password, password)
            elif user.password == password:
                user.password = generate_password_hash(password)
                db.session.commit()
                password_valid = True
        if password_valid:
            session["logged_in"] = True
            session["username"] = user.username
            session["role"] = user.role
            session["user_id"] = user.id
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    inspections = ProductInspection.query.order_by(ProductInspection.scan_date.desc()).all()
    compliant = sum(1 for item in inspections if item.compliance_status == "COMPLIANT")
    non_compliant = sum(1 for item in inspections if item.compliance_status == "NON-COMPLIANT")
    violation_total = sum(len(json.loads(item.violation_details or "[]")) for item in inspections)
    return render_template(
        "dashboard.html",
        inspections=inspections,
        stats={
            "total": len(inspections),
            "compliant": compliant,
            "non_compliant": non_compliant,
            "violations": violation_total,
        },
    )


@app.route("/scan", methods=["GET", "POST"])
@login_required
def scan():
    if request.method == "GET":
        return render_template("scan_product.html")

    file = request.files.get("image")
    if not file or file.filename == "":
        return render("scan_product.html", "Please select an image.", "danger")
    if not allowed_file(file.filename):
        return render("scan_product.html", "Unsupported format. Use JPG, JPEG or PNG.", "danger")

    filename = secure_filename(file.filename)
    filename = f"{os.urandom(8).hex()}_{filename}"
    file_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(file_path)

    valid, message = validate_image(file_path)
    if not valid:
        if os.path.exists(file_path):
            os.remove(file_path)
        return render("scan_product.html", message, "danger")

    try:
        processed = preprocess_image(file_path)
    except Exception:
        os.remove(file_path)
        return render("scan_product.html", "Image could not be processed. Please try a clearer image.", "danger")

    image_blurry = image_is_blurry(file_path)
    extracted_text, ocr_unavailable = extract_text_from_image(processed)
    extracted_text = extracted_text or ""
    declarations = extract_declarations(extracted_text)

    barcode = request.form.get("barcode", "").strip()[:100] or decode_barcode(file_path)
    if not barcode:
        barcode = NOT_DETECTED
    details = detect_product_details(extracted_text, barcode)
    catalog_product = (
        Product.query.filter_by(barcode=barcode).first()
        if barcode != NOT_DETECTED
        else None
    )
    if catalog_product:
        details.update({
            "product_name": catalog_product.product_name,
            "brand": catalog_product.brand,
            "category": catalog_product.category,
            "package_size": catalog_product.package_size,
            "mrp": catalog_product.mrp,
            "confidence": 95,
        })

    if catalog_product:
        declarations["Product Name"] = catalog_product.product_name
        declarations["Net Quantity"] = catalog_product.package_size
        declarations["MRP"] = catalog_product.mrp
    rules = ComplianceRule.query.all()
    check = check_compliance(declarations, extracted_text, ocr_unavailable, rules)
    product_name = details["product_name"]

    inspection = ProductInspection(
        product_name=product_name,
        manufacturer_name=declarations["Manufacturer / Packer / Importer Name"],
        manufacturer_address=declarations["Manufacturer / Packer Address"],
        net_quantity=declarations["Net Quantity"],
        mrp=declarations["MRP"],
        manufacturing_date=declarations["Manufacturing / Packing Date"],
        consumer_care=declarations["Consumer Care Details"],
        image_filename=filename,
        extracted_text=extracted_text,
        compliance_status=check["status"],
        compliance_score=check["score"],
        violation_details=json.dumps(check["violations"]),
        brand=details["brand"],
        category=details["category"],
        package_type=details["package_type"],
        barcode=details["barcode"],
        expiry_date=details["expiry_date"],
        ingredients=details["ingredients"],
        detection_confidence=details["confidence"],
        image_blurry=image_blurry,
    )
    db.session.add(inspection)
    db.session.commit()
    return redirect(url_for("result", inspection_id=inspection.id))


def render(template_name, message, category="danger"):
    flash(message, category)
    if template_name == "scan_product.html":
        return render_template(template_name)
    return render_template(template_name)


def inspection_result_context(inspection):
    violations = json.loads(inspection.violation_details or "[]")
    declarations = {
        "Product Name": inspection.product_name,
        "Manufacturer / Packer / Importer Name": inspection.manufacturer_name,
        "Manufacturer / Packer Address": inspection.manufacturer_address,
        "Net Quantity": inspection.net_quantity,
        "MRP": inspection.mrp,
        "Manufacturing / Packing Date": inspection.manufacturing_date,
        "Consumer Care Details": inspection.consumer_care,
    }
    check_names = list(declarations.keys())[1:]
    enabled_rule_keys = {
        rule.key for rule in ComplianceRule.query.filter_by(enabled=True).all()
    }
    name_to_key = {
        "Manufacturer / Packer / Importer Name": "manufacturer_name",
        "Manufacturer / Packer Address": "manufacturer_address",
        "Net Quantity": "net_quantity",
        "MRP": "mrp",
        "Manufacturing / Packing Date": "manufacturing_date",
        "Consumer Care Details": "consumer_care",
    }
    checklist = []
    for name in check_names:
        if name_to_key.get(name) not in enabled_rule_keys:
            continue
        value = declarations[name]
        present = value and value != "Not Detected"
        checklist.append({
            "name": name,
            "value": value,
            "status": "Present" if present else "Missing",
            "explanation": f"{name} was detected." if present else f"{name} was not detected.",
        })
    return declarations, checklist, violations


@app.route("/result/<int:inspection_id>")
@login_required
def result(inspection_id):
    inspection = db.session.get(ProductInspection, inspection_id)
    if not inspection:
        flash("Inspection record not found.", "danger")
        return redirect(url_for("dashboard"))
    declarations, checklist, violations = inspection_result_context(inspection)
    ocr_unavailable = not bool((inspection.extracted_text or "").strip())
    return render_template(
        "result.html",
        inspection=inspection,
        declarations=declarations,
        checklist=checklist,
        violations=violations,
        demo_mode=ocr_unavailable,
        saved_product=Product.query.filter(
            or_(
                Product.barcode == inspection.barcode,
                db.func.lower(Product.product_name) == inspection.product_name.lower(),
            )
        ).first() if inspection.product_name != NOT_DETECTED else None,
    )


def product_form_values(source=None):
    if isinstance(source, Product):
        return {
            "product_name": source.product_name,
            "brand": source.brand,
            "category": source.category,
            "barcode": source.barcode or "",
            "package_size": source.package_size,
            "mrp": source.mrp,
            "image_filename": source.image_filename,
        }
    if isinstance(source, ProductInspection):
        return {
            "product_name": source.product_name,
            "brand": source.brand,
            "category": source.category,
            "barcode": "" if source.barcode == NOT_DETECTED else source.barcode,
            "package_size": source.net_quantity,
            "mrp": source.mrp,
            "image_filename": source.image_filename,
        }
    return {
        "product_name": request.form.get("product_name", "").strip(),
        "brand": request.form.get("brand", "").strip() or NOT_DETECTED,
        "category": request.form.get("category", "").strip() or NOT_DETECTED,
        "barcode": request.form.get("barcode", "").strip() or None,
        "package_size": request.form.get("package_size", "").strip() or NOT_DETECTED,
        "mrp": request.form.get("mrp", "").strip() or NOT_DETECTED,
        "image_filename": request.form.get("image_filename", "").strip(),
    }


def save_product(values, existing=None):
    product_name = values["product_name"].strip()
    if not product_name or product_name == NOT_DETECTED:
        return None, "A detected or manually entered product name is required."
    barcode = values["barcode"] or None
    duplicate = None
    if barcode:
        duplicate = Product.query.filter_by(barcode=barcode).first()
    if not duplicate:
        duplicate = Product.query.filter(
            db.func.lower(Product.product_name) == product_name.lower()
        ).first()
    if duplicate and (existing is None or duplicate.id != existing.id):
        return duplicate, "A product with this barcode or name already exists."

    product = existing or Product()
    product.product_name = product_name
    product.brand = values["brand"] or NOT_DETECTED
    product.category = values["category"] or NOT_DETECTED
    product.barcode = barcode
    product.package_size = values["package_size"] or NOT_DETECTED
    product.mrp = values["mrp"] or NOT_DETECTED
    product.image_filename = values["image_filename"]
    db.session.add(product)
    db.session.commit()
    return product, None


@app.route("/products")
@login_required
def products():
    search = request.args.get("q", "").strip()
    query = Product.query
    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(
            Product.product_name.ilike(pattern),
            Product.brand.ilike(pattern),
            Product.category.ilike(pattern),
            Product.barcode.ilike(pattern),
        ))
    items = query.order_by(Product.date_added.desc()).all()
    return render_template("products.html", products=items, search=search)


@app.route("/products/new", methods=["GET", "POST"])
@login_required
def new_product():
    inspection_id = request.values.get("inspection_id", type=int)
    inspection = db.session.get(ProductInspection, inspection_id) if inspection_id else None
    if request.method == "POST":
        values = product_form_values()
        product, error = save_product(values)
        if error:
            flash(error, "danger")
            return render_template("product_form.html", values=values, editing=False)
        flash("Product saved to inventory.", "success")
        return redirect(url_for("products"))

    values = product_form_values(inspection) if inspection else product_form_values()
    return render_template("product_form.html", values=values, editing=False)


@app.route("/products/save/<int:inspection_id>", methods=["POST"])
@login_required
def save_scanned_product(inspection_id):
    inspection = db.session.get(ProductInspection, inspection_id)
    if not inspection:
        flash("Scan result not found.", "danger")
        return redirect(url_for("products"))
    values = product_form_values(inspection)
    product, error = save_product(values)
    if error:
        flash(error, "warning")
        return redirect(url_for("result", inspection_id=inspection.id))
    action = request.form.get("action")
    message = "Product added to inventory." if action == "inventory" else "Product saved."
    flash(message, "success")
    return redirect(url_for("result", inspection_id=inspection.id))


@app.route("/scan/<int:inspection_id>/edit", methods=["GET", "POST"])
@login_required
def edit_scan_details(inspection_id):
    inspection = db.session.get(ProductInspection, inspection_id)
    if not inspection:
        flash("Scan result not found.", "danger")
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        values = product_form_values()
        if not values["product_name"] or values["product_name"] == NOT_DETECTED:
            flash("A product name is required.", "danger")
            return render_template(
                "product_form.html", values=values, scan_editing=True, inspection=inspection
            )
        inspection.product_name = values["product_name"]
        inspection.brand = values["brand"]
        inspection.category = values["category"]
        inspection.barcode = values["barcode"] or NOT_DETECTED
        inspection.net_quantity = values["package_size"]
        inspection.mrp = values["mrp"]
        db.session.commit()
        flash("Scan details updated.", "success")
        return redirect(url_for("result", inspection_id=inspection.id))
    return render_template(
        "product_form.html",
        values=product_form_values(inspection),
        scan_editing=True,
        inspection=inspection,
    )


@app.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
def edit_product(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("products"))
    if request.method == "POST":
        values = product_form_values()
        updated, error = save_product(values, existing=product)
        if error:
            flash(error, "danger")
            return render_template(
                "product_form.html", values=values, editing=True, product=product
            )
        flash("Product details updated.", "success")
        return redirect(url_for("products"))
    return render_template(
        "product_form.html", values=product_form_values(product), editing=True, product=product
    )


@app.route("/history")
@login_required
def history():
    inspections = ProductInspection.query.order_by(ProductInspection.scan_date.desc()).all()
    return render_template("history.html", inspections=inspections)


@app.route("/report/<int:inspection_id>")
@login_required
def report(inspection_id):
    inspection = db.session.get(ProductInspection, inspection_id)
    if not inspection:
        flash("Inspection record not found.", "danger")
        return redirect(url_for("dashboard"))
    declarations, checklist, violations = inspection_result_context(inspection)
    return render_template(
        "report.html",
        inspection=inspection,
        declarations=declarations,
        checklist=checklist,
        violations=violations,
    )


@app.route("/reports")
@login_required
def reports():
    inspections = ProductInspection.query.order_by(ProductInspection.scan_date.desc()).all()
    compliant = sum(1 for item in inspections if item.compliance_status == "COMPLIANT")
    non_compliant = sum(1 for item in inspections if item.compliance_status == "NON-COMPLIANT")
    return render_template(
        "history.html",
        inspections=inspections,
        reports_page=True,
        report_stats={"total": len(inspections), "compliant": compliant, "non_compliant": non_compliant},
    )


@app.route("/profile")
@login_required
def profile():
    user = User.query.filter_by(username=session["username"]).first()
    return render_template("profile.html", user=user)


@app.route("/admin/users", methods=["GET", "POST"])
@admin_required
def manage_users():
    if request.method == "POST":
        action = request.form.get("action", "create")

        if action == "create":
            username = request.form.get("username", "").strip()
            full_name = request.form.get("full_name", "").strip()
            password = request.form.get("password", "")
            role = request.form.get("role", "Inspector")
            if not username or not password or role not in ("Administrator", "Inspector"):
                flash("Username, password and role are required.", "danger")
            elif User.query.filter_by(username=username).first():
                flash("That username already exists.", "danger")
            else:
                db.session.add(User(
                    username=username,
                    full_name=full_name or username,
                    password=generate_password_hash(password),
                    role=role,
                ))
                db.session.commit()
                flash("User account created.", "success")

        elif action == "edit":
            user_id = request.form.get("user_id")
            user = db.session.get(User, int(user_id)) if user_id else None
            if not user:
                flash("User not found.", "danger")
            else:
                username = request.form.get("username", "").strip()
                existing = User.query.filter_by(username=username).first()
                if not username:
                    flash("Username is required.", "danger")
                elif existing and existing.id != user.id:
                    flash("That username is already in use.", "danger")
                else:
                    user.username = username
                    user.full_name = request.form.get("full_name", "").strip() or username
                    user.role = request.form.get("role", "Inspector")
                    new_password = request.form.get("password", "")
                    if new_password:
                        user.password = generate_password_hash(new_password)
                    db.session.commit()
                    flash("User account updated.", "success")

        elif action == "delete":
            user_id = request.form.get("user_id")
            user = db.session.get(User, int(user_id)) if user_id else None
            if not user:
                flash("User not found.", "danger")
            elif user.username == "admin" or user.id == session.get("user_id"):
                flash("The default administrator account and active account cannot be deleted.", "danger")
            else:
                db.session.delete(user)
                db.session.commit()
                flash("User account deleted.", "success")

        return redirect(url_for("manage_users"))

    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("manage_users.html", users=users)


@app.route("/admin/rules", methods=["GET", "POST"])
@admin_required
def manage_rules():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "toggle":
            rule_id = request.form.get("rule_id")
            rule = db.session.get(ComplianceRule, int(rule_id)) if rule_id else None
            if rule:
                rule.enabled = not rule.enabled
                db.session.commit()
                flash("Compliance rule updated.", "success")
        elif action == "edit":
            rule_id = request.form.get("rule_id")
            rule = db.session.get(ComplianceRule, int(rule_id)) if rule_id else None
            label = request.form.get("label", "").strip()
            if rule and label:
                rule.label = label
                db.session.commit()
                flash("Rule name updated.", "success")
        return redirect(url_for("manage_rules"))

    rules = ComplianceRule.query.order_by(ComplianceRule.id).all()
    return render_template("manage_rules.html", rules=rules)


@app.route("/uploads/<path:filename>")
@login_required
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


@app.errorhandler(413)
def file_too_large(error):
    flash("The uploaded image is too large. Maximum size is 10 MB.", "danger")
    return redirect(url_for("scan"))


@app.errorhandler(404)
def not_found(error):
    return render_template("base.html", page_error="404 - Page not found"), 404


if __name__ == "__main__":
    app.run(debug=True)
