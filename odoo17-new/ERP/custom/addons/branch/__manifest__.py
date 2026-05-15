# Part of BrowseInfo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Multiple Branch Unit Operation Setup for All Applications Odoo',
    'version': '17.0.0.4',
    'category': 'Sales',
    'summary': 'Multiple Invoicing branch billing Multi Branches multi company',
    "description": """
       Multiple Unit operation management for single company Multiple Branch management for single company
    """,
    'author': 'ECS',
    # # 'depends': ['base', 'sale_management', 'purchase', 'stock', 'account', 'purchase_stock','web',],
    'depends': ['base', 'sale_management', 'purchase', 'stock', 'account', 'purchase_stock','web','hr','project'],
    # 'uninstall_hook': '_uninstall_hook',
    'data': [
        'security/branch_security.xml',
        'security/multi_branch.xml',
        'security/ir.model.access.csv',
        'views/res_branch_view.xml',
        'views/inherited_res_users.xml',
        'views/inherited_sale_order.xml',
        'views/inherited_stock_picking.xml',
        'views/inherited_stock_move.xml',
        'views/inherited_account_invoice.xml',
        'views/inherited_purchase_order.xml',
        # # 'views/inherited_stock_warehouse.xml',
        # # 'views/inherited_stock_location.xml',
        # # 'views/inherited_account_bank_statement.xml',
        # # 'wizard/inherited_account_payment.xml',
        # # 'views/inherited_product.xml',
        # # 'views/inherited_partner.xml',
    ],
    'assets': {    
        'web.assets_qweb': [
            'branch/static/src/xml/branch.xml'
        ],
        'web.assets_backend': [
            # # 'branch/static/src/js/branch_service.js',
            # # 'branch/static/src/js/session.js',
        ]
    },
    'license' : 'OPL-1',
    'demo': [],
    'test': [],
    'installable': True,
    'auto_install': False,
    "images":['static/description/Banner.png'],
    # # 'post_init_hook': 'post_init_hook',
}

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
