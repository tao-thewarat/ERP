# -*- coding: utf-8 -*-
# Copyright 2018 Openinside co. W.L.L.
{
    "name": "Jasper All reports",
    "summary": "Jasper Report Server Integration, Jasper Report, Jasper Integration, Jasper Connector, Jasper View",
    "version": "17.0.1.2.1",
    'category': 'Extra Tools',
    "website": "https://www.open-cds.com",
	"description": """
		Tax report		 
    """,
    "author": "kitcle",
    "license": "OPL-1",
    "installable": True,
    "depends": [ 
        'oi_jasper_report',
        'account',
        'stock',
        'purchase_request',
        'purchase','sale','stock',
        'sale_advance_payment',
    ],
    "data": [   
        # # # 'security/jasper_data.xml',  
        # # # 'wizard/wizard_crm_view.xml',
        # # # 'security/ir.model.access.csv',
        'views/purchase.xml',
        'views/sale_order.xml',
        'views/account_move.xml',
        'views/account_payment.xml',
        'views/stock_picking_views.xml',
    ],
    'installable': True,
    'auto_install': False,    

    
}

