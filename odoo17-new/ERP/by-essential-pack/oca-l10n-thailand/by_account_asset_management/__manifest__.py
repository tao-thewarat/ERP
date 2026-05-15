{
    'name': 'Backyard Assets Management',
    'version': '17.0.1.0.0',
    'author': 'Backyard',
    'website': 'https://www.backyard.in.th',
    "license": "OPL-1",
    'category': 'Accounting & Finance',
    'depends': [
        'base_princ_customizations', 
        'account_asset_management', 
    ],
    'data': [
        'views/account_asset_view.xml',
        'views/menuitem.xml',
        'wizard/wiz_account_asset_report.xml',
    ],
    'installable': True,
    'maintainers': ['Backyard'],
}
