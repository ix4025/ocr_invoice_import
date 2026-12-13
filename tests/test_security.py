import io
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from PIL import Image


@tagged("post_install", "-at_install")
class TestOcrSecurity(TransactionCase):
    def test_non_accountant_cannot_start_ocr(self):
        user = self.env["res.users"].create({
            "name": "OCR security test",
            "login": "ocr-security-test",
            "groups_id": [(6, 0, [self.env.ref("base.group_user").id])],
        })
        with self.assertRaises(AccessError):
            self.env["account.move"].with_user(user).action_ocr_invoice()

    def test_invalid_image_is_rejected(self):
        with self.assertRaises(UserError):
            self.env["account.move"]._extract_ocr_text(b"not a PDF or image")

    def test_valid_image_reaches_local_ocr(self):
        stream = io.BytesIO()
        Image.new("RGB", (80, 60), "white").save(stream, format="PNG")
        model = "odoo.addons.ocr_invoice_import_audit.models.account_move.pytesseract.image_to_string"
        with patch(model, return_value="Factura de prueba") as image_to_text:
            result = self.env["account.move"]._extract_ocr_text(stream.getvalue())
        self.assertEqual(result, "Factura de prueba")
        self.assertEqual(image_to_text.call_args.kwargs["timeout"], 20)

    def test_non_accountant_cannot_open_review(self):
        user = self.env["res.users"].create({
            "name": "OCR review security test",
            "login": "ocr-review-security-test",
            "groups_id": [(6, 0, [self.env.ref("base.group_user").id])],
        })
        review = self.env["ocr.invoice.review"].with_user(user).with_context(default_move_id=1)
        with self.assertRaises(AccessError):
            review.default_get(["move_id"])

    def test_account_rule_cannot_reference_another_company_supplier(self):
        other_company = self.env["res.company"].create({"name": "OCR Isolation Test Company"})
        supplier = self.env["res.partner"].create({
            "name": "OCR Isolation Test Supplier",
            "supplier_rank": 1,
            "company_id": other_company.id,
        })
        account = self.env["account.account"].create({
            "name": "OCR Security Test Expense",
            "code": "ZZOCRTEST",
            "account_type": "expense",
            "company_id": self.env.company.id,
        })
        with self.assertRaises(ValidationError):
            self.env["ocr.account.rule"].create({
                "name": "Invalid cross-company rule",
                "company_id": self.env.company.id,
                "partner_id": supplier.id,
                "keyword": "security test",
                "account_id": account.id,
            })
