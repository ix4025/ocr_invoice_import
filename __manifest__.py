{
    'name': 'OCR Invoice Import',
    'version': '17.0.1.0.0',
    'category': 'Accounting',
    'summary': 'Escanea facturas proveedoras con OCR y OpenAI',
    'author': 'Community contributors',
    'license': 'AGPL-3',
    'depends': [
        'account',
        'mail',
        'base_setup',
        'l10n_latam_invoice_document',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/ir_rules.xml',
        'views/ocr_account_rule_views.xml',
        'views/ocr_invoice_review_views.xml',
        'views/account_move_view.xml',
        'views/res_config_settings_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'external_dependencies': {
        'python': ['pytesseract', 'pdf2image', 'Pillow', 'openai'],
    },
}

