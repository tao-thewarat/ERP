{
    'name': 'BY Thai Localization - Payment Cheque',
    'version': '17.0.1.0.0',
    'author': 'Backyard',
    'website': 'https://www.backyard.in.th',
    'category': 'Localization/Asia',
    'license': 'OPL-1',
    'depends': [
        'base_princ_customizations', 
        'account_check_printing_report_base',
        'account_check_date',
        'account_check_printing',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/report_cheque_bay.xml',
        'report/account_check_writing_report.xml',
        'report/account_payment_cheque_report.xml',
        'security/account_payment_cheque_security.xml',
        'views/account_payment_cheque.xml',
        'views/account_payment.xml',
        'wizard/payment_cheque_cancel_reason_wizard.xml',
        'wizard/payment_cheque_void_reason_wizard.xml',
        'wizard/print_prenumbered_checks_views.xml',
        'data/account_payment_method_data.xml',
        'views/account_payment_register_views.xml',
        'views/account_journal_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'by_account_payment_cheque/static/src/img/stamp .png',
        ],
    },
    'images': [
        'static/src/img/stamp.png',
    ],
    'installable': True,
    'maintainers': ['Backyard'],
}
