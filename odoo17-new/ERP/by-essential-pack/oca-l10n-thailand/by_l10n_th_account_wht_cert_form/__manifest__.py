{
    'name': 'BY Thai Localization - Extended Account WHT Cert Form',
    'version': '17.0.1.0.0',
    'author': 'Backyard',
    'website': 'https://www.backyard.in.th',
    'license': 'OPL-1',
    'category': 'Localization/Asia',
    'depends': [
        'base_princ_customizations', 
        'by_l10n_th_account_tax',
        'l10n_th_account_wht_cert_form'
    ],
    'data': [
        'reports/withholding_tax_cert_form_view.xml',
    ],
    'assets': {
        'web.report_assets_common': [
            'by_l10n_th_account_wht_cert_form/static/src/scss/style_report.scss',
        ],
    },
    'installable': True,
    'maintainers': ['Backyard'],
}
