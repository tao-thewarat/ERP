{
    'name': "Backyard Stock Valuation",
    'summary': """Custom Stock Valuation""",
    'version': '17.0.1.0.0',
    'author': 'Backyard',
    'license': 'LGPL-3',
    'depends': [
        'base_princ_customizations',
        'uom',
        'stock_account',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/stock_valuation_layer_views.xml',
        'wizard/stock_valuation_recaculation_views.xml',
    ],
}
