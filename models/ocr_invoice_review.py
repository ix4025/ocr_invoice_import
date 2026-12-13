from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError


class OcrInvoiceReview(models.TransientModel):
    _name = "ocr.invoice.review"
    _description = "Revisión de factura OCR"

    move_id = fields.Many2one("account.move", required=True, readonly=True)
    partner_id = fields.Many2one("res.partner", string="Proveedor", required=True, domain=[("supplier_rank", ">", 0)])
    invoice_date = fields.Date(string="Fecha de factura")
    invoice_date_due = fields.Date(string="Vencimiento")
    ref = fields.Char(string="Número de factura")
    document_type_id = fields.Many2one("l10n_latam.document.type", string="Tipo de comprobante")
    document_letter = fields.Selection([("A", "A"), ("B", "B"), ("C", "C")], string="Letra leída del PDF", readonly=True)
    line_ids = fields.One2many("ocr.invoice.review.line", "review_id", string="Conceptos")
    currency_id = fields.Many2one("res.currency", related="move_id.currency_id")
    document_total = fields.Monetary(string="Total del PDF", currency_field="currency_id")
    document_subtotal = fields.Monetary(string="Subtotal del PDF", currency_field="currency_id")
    document_tax = fields.Monetary(string="IVA del PDF", currency_field="currency_id")
    calculated_total = fields.Monetary(string="Total calculado por Odoo", currency_field="currency_id", compute="_compute_totals")
    difference = fields.Monetary(string="Diferencia", currency_field="currency_id", compute="_compute_totals")
    ocr_ai_model = fields.Char(string="Modelo IA")
    ocr_prompt_tokens = fields.Integer(string="Tokens de entrada")
    ocr_completion_tokens = fields.Integer(string="Tokens de salida")

    @api.depends("line_ids.quantity", "line_ids.price_unit", "line_ids.tax_ids", "document_total")
    def _compute_totals(self):
        for review in self:
            total = 0.0
            for line in review.line_ids:
                taxes = line.tax_ids.with_company(review.move_id.company_id)
                result = taxes.compute_all(
                    line.price_unit,
                    currency=review.currency_id,
                    quantity=line.quantity,
                    product=line.product_id,
                    partner=review.partner_id,
                    handle_price_include=False,
                )
                total += result["total_included"]
            review.calculated_total = review.currency_id.round(total)
            review.difference = review.currency_id.round(review.calculated_total - review.document_total)

    @api.model
    def default_get(self, names):
        result = super().default_get(names)
        if not self.env.user.has_group("account.group_account_user"):
            raise AccessError("Solo los usuarios de Contabilidad pueden abrir una revisión OCR.")
        move = self.env["account.move"].browse(self.env.context.get("default_move_id"))
        if not move.exists():
            return result
        move.check_access_rights("read")
        move.check_access_rule("read")
        if move.move_type != "in_invoice" or move.state != "draft" or move.ocr_review_state != "review":
            raise UserError("La factura no tiene una revisión OCR pendiente.")
        result.update({
            "move_id": move.id,
            "partner_id": move.partner_id.id,
            "invoice_date": move.invoice_date,
            "invoice_date_due": move.invoice_date_due,
            "ref": move.ref,
            "document_total": move.ocr_document_total,
            "document_subtotal": move.ocr_document_subtotal,
            "document_tax": move.ocr_document_tax,
            "document_type_id": move.l10n_latam_document_type_id.id,
            "document_letter": move.ocr_document_letter,
            "ocr_ai_model": move.ocr_ai_model,
            "ocr_prompt_tokens": move.ocr_prompt_tokens,
            "ocr_completion_tokens": move.ocr_completion_tokens,
            "line_ids": [(0, 0, {
                "source_line_id": line.id,
                "name": line.name,
                "product_id": line.product_id.id,
                "quantity": line.quantity,
                "price_unit": line.price_unit,
                "account_id": line.account_id.id,
                "tax_ids": [(6, 0, line.tax_ids.ids)],
            }) for line in move.invoice_line_ids],
        })
        return result

    def action_confirm(self):
        self.ensure_one()
        move = self.move_id
        if not self.env.user.has_group("account.group_account_user"):
            raise AccessError("Solo los usuarios de Contabilidad pueden confirmar una revisión OCR.")
        move.check_access_rights("write")
        move.check_access_rule("write")
        if move.state != "draft" or move.move_type != "in_invoice":
            raise UserError("Solo se pueden revisar facturas de proveedor en borrador.")
        if move.ocr_review_state != "review":
            raise UserError("Esta factura no tiene una revisión OCR pendiente o ya fue confirmada.")
        if not self.partner_id or not self.line_ids:
            raise UserError("Completá el proveedor y al menos un concepto.")
        if self.partner_id.supplier_rank <= 0:
            raise UserError("El contacto elegido no está configurado como proveedor.")
        if self.partner_id.company_id and self.partner_id.company_id != move.company_id:
            raise UserError("El proveedor seleccionado pertenece a otra empresa.")
        if not self.document_total:
            raise UserError("Completá el total impreso en el PDF antes de confirmar.")
        if not self.document_letter:
            raise UserError("No se pudo identificar la letra A, B o C del comprobante. Revisá el PDF y volvé a escanearlo.")
        expected_code = {"A": "1", "B": "6", "C": "11"}[self.document_letter]
        if not self.document_type_id or self.document_type_id.code != expected_code:
            raise UserError("La factura del PDF es %s y el tipo seleccionado en Odoo no coincide. Seleccioná Facturas %s." % (self.document_letter, self.document_letter))
        if abs(self.difference) >= 1.0:
            raise UserError("El total del PDF y el total calculado por Odoo no coinciden. Corregí precios, cantidades o impuestos antes de confirmar.")
        for line in self.line_ids:
            if not line.name or not line.account_id:
                raise UserError("Cada concepto necesita descripción y cuenta contable.")
            if line.account_id.company_id != move.company_id:
                raise UserError("La cuenta contable debe pertenecer a la empresa de la factura.")
            account_type = line.account_id.account_type or ""
            allowed_account_types = {
                "asset_current", "asset_non_current", "asset_prepayments", "asset_fixed",
                "expense", "expense_depreciation", "expense_direct_cost",
            }
            if account_type not in allowed_account_types:
                raise UserError("Usá una cuenta de gasto o activo para las líneas de factura.")
            if line.product_id.company_id and line.product_id.company_id != move.company_id:
                raise UserError("El producto seleccionado pertenece a otra empresa.")
            if any(tax.company_id and tax.company_id != move.company_id for tax in line.tax_ids):
                raise UserError("Los impuestos de una línea deben pertenecer a la empresa de la factura.")

        line_commands = [(5, 0, 0)] + [(0, 0, {
                "name": line.name,
                "product_id": line.product_id.id,
                "quantity": line.quantity,
                "price_unit": line.price_unit,
                "account_id": line.account_id.id,
                "tax_ids": [(6, 0, line.tax_ids.ids)],
            }) for line in self.line_ids]
        move.write({
            "partner_id": self.partner_id.id,
            "invoice_date": self.invoice_date,
            "invoice_date_due": self.invoice_date_due,
            "ref": self.ref,
            "l10n_latam_document_type_id": self.document_type_id.id,
            "invoice_line_ids": line_commands,
            "ocr_review_state": "approved",
            "ocr_document_total": self.document_total,
        })
        final_difference = move.currency_id.round(self.document_total - move.amount_total)
        if abs(final_difference) > 0.0 and abs(final_difference) < 1.0:
            product_lines = move.invoice_line_ids.filtered(lambda line: line.display_type == "product")
            zero_vat = self.env["account.tax"].with_context(active_test=False).with_company(move.company_id).search([
                ("type_tax_use", "=", "purchase"),
                ("amount", "=", 0),
                ("company_id", "=", move.company_id.id),
            ], limit=1)
            if not zero_vat:
                raise UserError("No se encontró el impuesto de compra IVA 0% necesario para registrar el ajuste de redondeo.")
            adjustment_account = product_lines[-1].account_id if product_lines else False
            if not adjustment_account:
                raise UserError("No se pudo determinar la cuenta contable para el ajuste de redondeo.")
            adjustment = move.env["account.move.line"].create({
                "move_id": move.id,
                "name": "Ajuste de redondeo OCR",
                "quantity": 1.0,
                "price_unit": final_difference,
                "account_id": adjustment_account.id,
                "tax_ids": [(6, 0, zero_vat.ids)],
            })
            adjustment.invalidate_recordset()
            move.invalidate_recordset(["amount_untaxed", "amount_tax", "amount_total", "line_ids"])
        if not move.currency_id.is_zero(move.amount_total - self.document_total):
            raise UserError("El total final de Odoo (%s) no coincide con el total del PDF (%s). La revisión no se guardó." % (move.amount_total, self.document_total))
        move.action_ocr_crear_reglas_desde_factura()
        return {"type": "ir.actions.act_window", "res_model": "account.move", "res_id": move.id, "view_mode": "form"}


class OcrInvoiceReviewLine(models.TransientModel):
    _name = "ocr.invoice.review.line"
    _description = "Concepto de revisión OCR"

    review_id = fields.Many2one("ocr.invoice.review", required=True, ondelete="cascade")
    source_line_id = fields.Many2one("account.move.line", readonly=True)
    name = fields.Char(string="Concepto", required=True)
    product_id = fields.Many2one("product.product", string="Producto")
    quantity = fields.Float(string="Cantidad", default=1)
    price_unit = fields.Float(string="Precio unitario")
    account_id = fields.Many2one("account.account", string="Cuenta contable")
    tax_ids = fields.Many2many("account.tax", string="Impuestos")
