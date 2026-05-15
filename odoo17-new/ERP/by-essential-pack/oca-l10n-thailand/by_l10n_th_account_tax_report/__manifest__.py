{
    'name': 'BY Thai Localization - Extended Account Tax Report',
    'version': '17.0.1.0.0',
    'author': 'Backyard',
    'website': 'https://www.backyard.in.th',
    'license': 'OPL-1',
    'category': 'Localization/Asia',
    'depends': [
        'base_princ_customizations', 
        'by_l10n_th_account_tax',
        'l10n_th_account_tax_report'
    ],
    'data': [
        'reports/wht_report.xml',
        'wizard/tax_report_wizard_view.xml',
        'reports/tax_report_rd.xml',
        'reports/wht_report_rd.xml',
    ],
    'assets': {
        'web.report_assets_common': [
            'by_l10n_th_account_tax_report/static/src/scss/style_report.scss',
        ],
    },
    'installable': True,
    'maintainers': ['Backyard'],
}
