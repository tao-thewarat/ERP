{
    'name': 'Backyard Account Payment',
    'version': '17.0.1.0.0',
    'author': 'Backyard',
    'website': 'https://www.backyard.in.th',
    "license": "OPL-1",
    'category': 'Localization/Asia',
    'depends': [
        'base_princ_customizations', 
        'by_account', 
        'account_payment_multi_deduction', 
        'mail',
        'by_purchase',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/account_payment_views.xml',
        'wizards/account_payment_register_views.xml',
    ],
    'installable': True,
    'maintainers': ['Backyard'],
}
