import unittest

from compliance_checker import check_compliance
from product_recognition import NOT_DETECTED, detect_product_details


class ProductRecognitionTests(unittest.TestCase):
    def test_extracts_only_visible_label_details(self):
        details = detect_product_details(
            "Product Name: Fresh Milk\n"
            "Brand: Meadow Farms\n"
            "Milk packet\n"
            "Net Quantity: 500 ml\n"
            "MRP Rs. 32.00\n"
            "Mfg Date: 12/10/2026\n"
            "Expiry Date: 18/10/2026\n"
            "Ingredients: Pasteurized toned milk"
        )

        self.assertEqual(details["product_name"], "Fresh Milk")
        self.assertEqual(details["brand"], "Meadow Farms")
        self.assertEqual(details["category"], "Dairy")
        self.assertEqual(details["package_type"], "Packet")
        self.assertEqual(details["package_size"], "500 ml")
        self.assertEqual(details["mrp"], "Rs. 32.00")
        self.assertEqual(details["manufacturing_date"], "12/10/2026")
        self.assertEqual(details["expiry_date"], "18/10/2026")
        self.assertEqual(details["ingredients"], "Pasteurized toned milk")
        self.assertEqual(details["barcode"], NOT_DETECTED)

    def test_empty_ocr_does_not_invent_product_details(self):
        details = detect_product_details("")

        self.assertEqual(details["product_name"], NOT_DETECTED)
        self.assertEqual(details["brand"], NOT_DETECTED)
        self.assertEqual(details["category"], NOT_DETECTED)
        self.assertEqual(details["package_size"], NOT_DETECTED)
        self.assertEqual(details["mrp"], NOT_DETECTED)
        self.assertEqual(details["confidence"], 0)

    def test_unmatched_barcode_is_retained_without_claiming_product_identity(self):
        details = detect_product_details("", barcode="8901234567890")

        self.assertEqual(details["barcode"], "8901234567890")
        self.assertEqual(details["product_name"], NOT_DETECTED)
        self.assertEqual(details["confidence"], 35)

    def test_unreadable_label_requires_manual_review(self):
        result = check_compliance({}, extracted_text="", demo_mode=True)

        self.assertEqual(result["status"], "NEEDS MANUAL REVIEW")
        self.assertTrue(any(item["name"] == "OCR Readability" for item in result["violations"]))


if __name__ == "__main__":
    unittest.main()
