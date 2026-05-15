# -*- coding: utf-8 -*-
{
    'name': "Universal Discount",

    'summary': """
        Universal Discount v17.0""",

    'description': """
        - Apply a field in Sales, Purchase and Invoice module to calculate discount after the order lines are inserted.
        - Discount values can be given in two types:
           
           - In Percent
           - In Amount
    """,

    'author': "Ksolves India Ltd.",
    'website': "https://store.ksolves.com/",
    'category': 'Sales Management',
    'version': '1.2.1',
    'license': 'LGPL-3',
    'currency': 'EUR',
    'depends': ['base', 'sale', 'purchase', 'sale_management'],

    'data': [
        'views/ks_sale_order.xml',
        'views/ks_account_invoice.xml',
        # 'views/ks_purchase_order.xml',
        # 'views/ks_account_invoice_supplier_form.xml',
        # 'views/ks_account_account.xml',

    ],

}
