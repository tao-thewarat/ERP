# -*- coding: utf-8 -*-
# Copyright (C) 2011 Almacom (Thailand) Ltd.
# All rights reserved.

{
    'name' : 'CDS Thai Accounting',
    "version": "17.2.1",
    "author": "CDS",
    "website": "https://CDS.com",
    "license": "AGPL-3",
    'description': """
        Thai Accounting for odoo17
    """,
    'category': 'Accounting',
    'depends' : [
        'base',
        'account',
        'om_account_asset',
        'om_account_accountant',
        # 'l10n_th_account_tax',
        'branch',
        'document_management_system',
        # 'ap_cancel_reason',
        'ap_order_type',
        'account_manual_currency',
      


    ],
    'data': [

        
        'security/ir.model.access.csv',
        # # # # # 'report/paperformat.xml',
        'views/base_menus.xml',
        
        'wizard/wizard_create_bank_charge_view.xml',
        'wizard/wizard_select_invoice_view.xml',
        'wizard/wizard_select_bill_issue_view.xml',
        
        # # # # # 'wizard/account_asset_dispose_views.xml',
        
        # # # # # 'wizard/wizard_report_fixed_assets_view.xml',
        # # # # # 'wizard/wizard_report_fixed_assets_estimate_view.xml',
        # # # # # 'wizard/wizard_report_fixed_assets_purchase_view.xml',
        # # # # # 'wizard/wizard_report_fixed_assets_salse_view.xml',
        
        'wizard/wizard_report_pnd3_view.xml',
        'wizard/wizard_report_pnd53_view.xml',
        'wizard/wizard_vat_line_view.xml',

        
        'wizard/select_chq_wizard_view.xml',

        
        # # # # # 'views/res_company_view.xml',

        
        'views/account_invoice_view.xml',
        
        'views/account_tax_line_view.xml',
        'views/account_tax_view.xml',
        
        'views/account_cash_move_view.xml',
        
        'views/account_journal_view.xml',
        

        'views/account_bank_move_view.xml',
        'views/account_cheque_view.xml',
        
        'views/account_bill_view.xml',
        'views/account_payment_view.xml',
        'views/account_move_preview_view.xml',


        

        # # # # # # # Fixed Asset
        # # # # # 'views/account_asset_views.xml',
        # # # # # 'views/account_asset_category_view.xml',

        # # # # # # # Advance
        'views/account_advance_view.xml',
        'views/account_advance_request_view.xml',
        'views/account_advance_clear_view.xml',

        
   

        # # # # # # # Petty Cash
        'views/account_petty_cash_menu.xml',
        'views/account_petty_received_view.xml',
        'views/account_petty_payment_view.xml',
        'views/account_petty_fund_view.xml',


    ],

    'installable': True,
    'application': True,
    'auto_install': False,

}
