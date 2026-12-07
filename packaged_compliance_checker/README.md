# Packaged Commodity Compliance Checking System Using OCR

A simple Flask and OCR prototype that scans packaged commodity labels and checks simplified mandatory declarations.

## Features
- Demo login and protected dashboard
- Administrator and Inspector roles
- Secure hashed passwords
- Administrator user and compliance-rule management
- Drag-and-drop image scanning
- OpenCV preprocessing and Tesseract OCR
- Rule-based compliance evaluation
- SQLite inspection history
- Printable HTML compliance reports
- Responsive Bootstrap interface

## Installation (Windows)
```powershell
cd "packaged_compliance_checker"
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Install Tesseract OCR separately from https://github.com/UB-Mannheim/tesseract/wiki and ensure `tesseract.exe` is on PATH. If unavailable, the application automatically uses sample demo OCR data.

## Run
```powershell
python app.py
```

Open http://127.0.0.1:5000

## Demo Accounts
- Administrator: Username `admin`, Password `admin123`
- Administrators can create Inspector accounts from **Manage Users**.
- Inspectors can scan labels and view reports, but cannot access user or rule management.
- Passwords are stored using Werkzeug secure password hashes.

## Limitations
This is a college demonstration. It does not validate every Legal Metrology requirement and all results should be manually verified.
