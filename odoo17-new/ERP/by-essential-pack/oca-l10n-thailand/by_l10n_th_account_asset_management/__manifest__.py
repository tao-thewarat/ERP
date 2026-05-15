{
    'name': 'BY Thai Localization - Extended Asset Management',
    'version': '17.0.1.0.0',
    'author': 'Backyard',
    'website': 'https://www.backyard.in.th',
    'license': 'OPL-1',
    'category': 'Localization/Asia',
    'depends': [
        'base_princ_customizations', 
        'l10n_th_account_asset_management', 
        'by_account',
        'account_asset_low_value',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/account_asset.xml',
        'views/account_asset_location_views.xml',
        'views/account_asset_profile.xml',
        'views/account_asset_remove.xml',
        'wizard/account_asset_modify_wizard.xml',
        'wizard/account_asset_transfer.xml'
    ],
    'installable': True,
    'maintainers': ['Backyard'],
}
