# -*- coding: utf-8 -*-



{
    'name': "ECS Account",
    'summary': "Account/Invoicing Module for cdssolution",
    'author': "cds",
    'website': "https://www.cdssolution.com/",
    'category': 'Account',
    'version': '17.0.1.0.2',
    'application': False,
    'installable': True,
    'license': 'OPL-1',
    'depends': [
        'base_princ_customizations',
        'base',
        'account',
        'stock',
        'account_billing',
        'l10n_th_account_tax',
        'by_contact',
        'ap_order_type',
        # # 'account_financial_report',
        'oi_jasper_report',
        'account_manual_currency',
        # 'by_doc_control',
        'l10n_th_partner',
        # 'by_sh_sync_fiscal_year'
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/analytic_security.xml',
        'security/multi_lang.xml',
        'views/delivery_term_views.xml',
        'views/account_remove_report.xml',
        'views/account_account_views.xml',
        'views/account_analytic_distribution_model_views.xml',
        'views/account_automatic_entry_wizard_views.xml',
        'views/account_billing.xml',
        'views/billing_schedule_view.xml',
        'views/account_info_for_billing_views.xml',
        'views/account_journal_views.xml',
        'views/account_move_line_views.xml',
        'views/account_move_views.xml',
        'views/account_payment.xml',
        'views/account_payment_register_views.xml',
        'views/account_tax_views.xml',

        'views/account_petty_view.xml',
        'views/account_petty_received_view.xml',
        'views/account_petty_payment_view.xml',
        'views/account_cash_move_view.xml',

        'views/account_advance_view.xml',
        'views/account_advance_request_view.xml',
        'views/account_advance_clear_view.xml',


        'views/res_bank_views.xml',
        'wizard/account_move_send_views.xml',
        'wizard/trial_balance_wizard_view.xml',
        'security/ir.model.access.csv',
        'data/jasperreports.xml',
        # 'data/mail_template_data.xml',
        'data/account_move_auto_reverse.xml',
        # 'data/document_control_data.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'by_account/static/src/js/hide_print.js',
            'by_account/static/src/scss/account_move_custom.scss',
        ],
    },
    'post_load': 'post_load_hook'
}
