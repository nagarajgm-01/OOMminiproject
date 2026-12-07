import re


def check_compliance(declarations, extracted_text="", demo_mode=False, enabled_rules=None):
    checklist = [
        ("Manufacturer / Packer / Importer Name", "Manufacturer / Packer / Importer Name"),
        ("Manufacturer / Packer Address", "Manufacturer / Packer Address"),
        ("Net Quantity", "Net Quantity"),
        ("MRP", "MRP"),
        ("Manufacturing / Packing Date", "Manufacturing / Packing Date"),
        ("Consumer Care Details", "Consumer Care Details"),
    ]
    results = []
    violations = []
    present_count = 0

    enabled_keys = None
    if enabled_rules is not None:
        enabled_keys = {rule.key for rule in enabled_rules if rule.enabled}
        key_to_name = {
            "manufacturer_name": "Manufacturer / Packer / Importer Name",
            "manufacturer_address": "Manufacturer / Packer Address",
            "net_quantity": "Net Quantity",
            "mrp": "MRP",
            "manufacturing_date": "Manufacturing / Packing Date",
            "consumer_care": "Consumer Care Details",
        }

    for name, key in checklist:
        rule_key = next((item_key for item_key, item_name in key_to_name.items() if item_name == name), None) if enabled_keys is not None else None
        if enabled_keys is not None and rule_key not in enabled_keys:
            continue
        value = declarations.get(key, "Not Detected")
        present = value and value != "Not Detected"
        status = "Present" if present else "Missing"
        explanation = f"{name} was detected in the extracted label text." if present else f"{name} was not detected."
        if present:
            present_count += 1
        else:
            violations.append({
                "name": name,
                "explanation": f"{name} declaration missing.",
            })
        results.append({"name": name, "value": value, "status": status, "explanation": explanation})

    score = round((present_count / len(checklist)) * 100)
    unclear = demo_mode or len((extracted_text or "").strip()) < 20
    unclear_patterns = ["unreadable", "unclear"]
    uncertain = not unclear and any(pattern in extracted_text.lower() for pattern in unclear_patterns)

    missing_count = len(violations)
    if missing_count:
        status = "NON-COMPLIANT"
    elif unclear or uncertain:
        status = "NEEDS MANUAL REVIEW"
        violations.append({
            "name": "OCR Readability",
            "explanation": "OCR output is uncertain or uses demo data, so manual verification is recommended.",
        })
    else:
        status = "COMPLIANT"

    return {
        "status": status,
        "score": score,
        "results": results,
        "violations": violations,
    }
