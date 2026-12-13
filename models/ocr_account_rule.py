import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class OcrAccountRule(models.Model):
    _name = "ocr.account.rule"
    _description = "Regla OCR de cuenta contable"
    _order = "sequence, partner_id desc, id"

    name = fields.Char(string="Nombre", required=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(string="Prioridad", default=10)
    company_id = fields.Many2one(
        "res.company",
        string="Empresa",
        required=True,
        default=lambda self: self.env.company,
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Proveedor",
        domain=[("supplier_rank", ">", 0)],
        help="Si se informa proveedor, la regla solo aplica a ese proveedor.",
    )
    keyword = fields.Char(
        string="Palabra clave / texto a buscar",
        required=True,
        help="Ejemplo: ausentismo laboral, alquiler de sonido, nafta, lavandería.",
    )
    match_type = fields.Selection(
        [
            ("contains", "Contiene"),
            ("exact", "Exacto"),
        ],
        string="Tipo de coincidencia",
        default="contains",
        required=True,
    )
    account_id = fields.Many2one(
        "account.account",
        string="Cuenta contable",
        required=True,
        domain=[("deprecated", "=", False)],
    )
    product_id = fields.Many2one(
        "product.product",
        string="Producto sugerido",
        help="Opcional. Si se completa, el OCR usará este producto para la línea.",
    )
    tax_ids = fields.Many2many(
        "account.tax",
        string="Impuestos sugeridos",
        domain=[("type_tax_use", "=", "purchase")],
        help="Opcional. Si se completa, reemplaza el IVA detectado por el OCR.",
    )
    note = fields.Text(string="Observaciones")

    @api.constrains("company_id", "partner_id", "account_id", "product_id", "tax_ids")
    def _check_company_consistency(self):
        for rule in self:
            if rule.partner_id.company_id and rule.partner_id.company_id != rule.company_id:
                raise ValidationError("El proveedor de la regla debe ser compartido o pertenecer a la misma empresa.")
            if rule.account_id.company_id != rule.company_id:
                raise ValidationError("La cuenta de la regla debe pertenecer a la misma empresa.")
            if rule.product_id.company_id and rule.product_id.company_id != rule.company_id:
                raise ValidationError("El producto de la regla pertenece a otra empresa.")
            if any(tax.company_id and tax.company_id != rule.company_id for tax in rule.tax_ids):
                raise ValidationError("Los impuestos de la regla pertenecen a otra empresa.")

    @api.model
    def _normalize_text(self, text):
        text = (text or "").lower()
        replacements = {
            "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u", "ñ": "n",
        }
        for src, dst in replacements.items():
            text = text.replace(src, dst)
        text = re.sub(r"[^a-z0-9]+", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    def _matches_description(self, description):
        self.ensure_one()
        desc = self._normalize_text(description)
        key = self._normalize_text(self.keyword)
        if not desc or not key:
            return False
        if self.match_type == "exact":
            return desc == key
        return key in desc
