import re

import cv2

try:
    import zxingcpp
except ImportError:
    zxingcpp = None


NOT_DETECTED = "Not Detected"

_CATEGORY_TERMS = {
    "Dairy": ("milk", "curd", "yogurt", "yoghurt", "paneer", "cheese", "butter", "ghee"),
    "Bakery / Snacks": ("biscuit", "cookie", "bread", "rusk", "cracker", "chips", "namkeen", "snack"),
    "Beverages": ("juice", "drink", "beverage", "water", "soda", "tea", "coffee"),
    "Staples": ("rice", "flour", "atta", "wheat", "dal", "pulse", "sugar", "salt"),
    "Personal Care": ("soap", "shampoo", "toothpaste", "detergent", "cleaner"),
    "Confectionery": ("chocolate", "candy", "toffee", "confectionery"),
    "Cooking Oils": ("oil", "edible oil"),
}


def decode_barcode(image_path):
    """Decode common QR and linear barcode formats from an image."""
    image = cv2.imread(image_path)
    if image is None:
        return None
    if zxingcpp is not None:
        barcodes = zxingcpp.read_barcodes(image)
        if barcodes:
            return barcodes[0].text.strip() or None
    detector = cv2.QRCodeDetector()
    value, _, _ = detector.detectAndDecode(image)
    return value.strip() if value else None


def detect_product_details(text, barcode=None):
    text = (text or "").strip()
    lines = [line.strip(" -:|") for line in text.splitlines() if line.strip()]
    searchable = text.lower()

    explicit_name = _capture(
        text,
        r"(?:product\s*name|product)\s*[:\-]\s*([^\n]{2,100})",
    )
    product_name = explicit_name or (lines[0][:100] if lines else NOT_DETECTED)

    brand = _capture(text, r"(?:brand|marketed\s+under)\s*[:\-]\s*([^\n]{2,80})")
    category = NOT_DETECTED
    for candidate, terms in _CATEGORY_TERMS.items():
        if any(re.search(r"\b" + re.escape(term) + r"\b", searchable) for term in terms):
            category = candidate
            break

    package_type = NOT_DETECTED
    for candidate, terms in (
        ("Packet", ("packet", "pouch", "sachet")),
        ("Carton", ("carton", "tetra pack")),
        ("Bottle", ("bottle",)),
        ("Jar", ("jar",)),
        ("Can", ("can", "tin")),
        ("Box", ("box",)),
    ):
        if any(re.search(r"\b" + re.escape(term) + r"\b", searchable) for term in terms):
            package_type = candidate
            break

    package_size = _capture(
        text,
        r"(?:net\s*(?:qty|quantity|wt\.?|weight)|contents?)\s*[:\-]?\s*"
        r"([0-9]+(?:\.[0-9]+)?\s*(?:kg|g|mg|ml|l|litres?|liters?|pcs?|pieces?))",
    )
    if package_size == NOT_DETECTED:
        package_size = _capture(
            text,
            r"\b([0-9]+(?:\.[0-9]+)?\s*(?:kg|g|mg|ml|l|litres?|liters?|pcs?|pieces?))\b",
        )

    mrp_value = _capture(
        text,
        r"(?:mrp|maximum\s+retail\s+price|retail\s+price)\s*[:\-]?\s*"
        r"(?:rs\.?|inr|₹)?\s*([0-9]+(?:[.,][0-9]{1,2})?)",
    )
    mrp = ("Rs. " + mrp_value) if mrp_value != NOT_DETECTED else NOT_DETECTED
    manufacturing_date = _capture(
        text,
        r"(?:mfg|manufacturing|packed|packing)\.?\s*(?:date|on)?\s*[:\-]?\s*"
        r"([0-9]{1,2}[./-][0-9]{1,2}[./-][0-9]{2,4})",
    )
    expiry_date = _capture(
        text,
        r"(?:exp(?:iry|iration)?|use\s+by|best\s+before)\.?\s*(?:date|on)?\s*[:\-]?\s*"
        r"([0-9]{1,2}[./-][0-9]{1,2}[./-][0-9]{2,4}|[A-Za-z]{3,9}\s+\d{4})",
    )
    ingredients = _capture(
        text,
        r"ingredients?\s*[:\-]\s*([^\n]{3,400})",
    )
    barcode = str(barcode).strip() if barcode and str(barcode).strip() else NOT_DETECTED

    evidence = sum(
        value != NOT_DETECTED
        for value in (product_name, category, brand, package_size, barcode)
    )
    confidence = min(95, 20 + evidence * 15) if text or barcode != NOT_DETECTED else 0
    return {
        "product_name": product_name,
        "brand": brand,
        "category": category,
        "package_type": package_type,
        "package_size": package_size,
        "barcode": barcode,
        "mrp": mrp,
        "manufacturing_date": manufacturing_date,
        "expiry_date": expiry_date,
        "ingredients": ingredients,
        "confidence": confidence,
    }


def _capture(text, pattern):
    match = re.search(pattern, text, re.IGNORECASE)
    if not match:
        return NOT_DETECTED
    value = match.group(1).strip(" :-|")
    return value if value else NOT_DETECTED
