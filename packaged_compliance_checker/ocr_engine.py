import os
import re
import pytesseract


DEMO_DATA = {
    "Product Name": "Golden Crunch Biscuits",
    "Manufacturer / Packer / Importer Name": "Demo Foods Private Limited",
    "Manufacturer / Packer Address": "Plot 21, Industrial Area, Bengaluru",
    "Net Quantity": "200 g",
    "MRP": "Rs. 60.00",
    "Manufacturing / Packing Date": "15/08/2026",
    "Consumer Care Details": "care@demofoods.example | 1800 123 456",
}


def clean_extracted_text(text):
    text = re.sub(r"[ \t]+", " ", text or "")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def extract_text_from_image(processed_image):
    if not _tesseract_available():
        return None, True
    try:
        text = pytesseract.image_to_string(processed_image, config="--psm 6")
        if not text or len(text.strip()) < 20:
            return None, True
        return clean_extracted_text(text), False
    except Exception:
        return None, True


def extract_declarations(text):
    text = text or ""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    combined = "\n".join(lines)
    lower = combined.lower()

    def find(pattern):
        match = re.search(pattern, combined, re.IGNORECASE)
        return match.group(1).strip(" :-") if match else "Not Detected"

    product_name = find(r"(?:product name|brand)\s*[:\-]?\s*([A-Za-z0-9 &'-]{3,80})")
    manufacturer_name = find(r"(?:manufacturer|packer|imported by|importer)\s*[:\-]?\s*([A-Za-z0-9 &.,'-]{3,100})")
    address = find(r"(?:address|mfg\.?\s*(?:address|addr))\s*[:\-]?\s*([A-Za-z0-9 ,.'/-]{5,180})")
    quantity = find(r"(?:net\s*(?:qty|quantity|wt\.?|weight)|contents)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?\s*(?:g|kg|ml|l|pcs))")
    mrp = find(r"(?:mrp|maximum retail price|retail price)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([0-9]+(?:[.,][0-9]+){0,2})")
    if mrp != "Not Detected":
        mrp = "Rs. " + mrp
    date = find(r"(?:mfg|manufacturing|packing|pack)\.?\s*(?:date|on)\s*[:\-]?\s*([0-9]{1,2}[./-][0-9]{1,2}[./-][0-9]{2,4})")
    consumer = find(r"(?:consumer care|customer care|care)\s*[:\-]?\s*([A-Za-z0-9@.+() /|:-]{5,180})")

    declarations = {
        "Product Name": product_name if product_name != "Not Detected" else ("Not Detected"),
        "Manufacturer / Packer / Importer Name": manufacturer_name,
        "Manufacturer / Packer Address": address,
        "Net Quantity": quantity,
        "MRP": mrp,
        "Manufacturing / Packing Date": date,
        "Consumer Care Details": consumer,
    }

    if declarations["Product Name"] == "Not Detected" and lines:
        declarations["Product Name"] = lines[0][:80]
    return declarations


def _tesseract_available():
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False
