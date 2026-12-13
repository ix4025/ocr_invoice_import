from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    ocr_openai_model = fields.Selection(
        selection=[
            ("gpt-4o-mini", "GPT-4o mini (económico)"),
            ("gpt-4o", "GPT-4o"),
            ("gpt-4.1-mini", "GPT-4.1 mini"),
            ("gpt-4.1", "GPT-4.1"),
        ],
        string="Modelo OpenAI para OCR",
        config_parameter="ocr_invoice_import.openai_model",
        default="gpt-4o-mini",
    )
