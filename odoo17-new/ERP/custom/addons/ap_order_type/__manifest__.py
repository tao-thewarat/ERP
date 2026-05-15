
# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Doc Order Type',
    'version': '17.0.1.0.2',
    'author': 'Odoo CDS, Odoo SA',
    'depends': ['account','purchase','sale','sale_management','branch'],
    'description': """Manage assets owned by a company or a person. 
        Keeps track of depreciation's, and creates corresponding journal entries""",
    'summary': 'Sales Management',
    'category': 'Sales Management',
    'sequence': 10,
    'website': 'https://www.cds.com',
    'license': 'LGPL-3',
    'images': ['static/description/assets.gif'],
    'data': [
        "security/ir.model.access.csv",
        # "security/security.xml",
        "views/sale_order_view.xml",
        "views/sale_order_type_view.xml",
        # # # # # # # # # # # # "views/account_invoice_view.xml",
        # # # # # # # # # # # # "views/res_partner_view.xml",
        "data/default_type.xml",
        "views/view_purchase_order_type.xml",
        "views/view_purchase_order.xml",
        # # # # # # # "views/stock_order_type_view.xml",
    ],
}
