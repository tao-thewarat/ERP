# -*- coding: utf-8 -*-
{
    'name': 'ECS Sale',
    'summary': 'Customized Sale',
    'version': '1.0.0',
    'description': """
      Customized Sale for Princ
    """,
    'author': 'ECS',
    'website': 'https://www.ecs.com',
    'application': False,
    'installable': True,
    'category': 'Sales/Sales',
    'depends': [
        'base_princ_customizations', 
        'base',
        'sale',
        'sale_fixed_discount',
        'by_account',

  
    ],
    'data': [
        'views/sale_order_views.xml',
        'views/res_partner_views.xml',
        'data/remove_report.xml',
        'views/product_view.xml',
        'data/jasperreports.xml',
        # # 'data/mail_template_data.xml',
        'security/ir.model.access.csv',
    ],

    'assets': {
        'web.assets_backend': [
            'by_sale/static/src/css/style.scss', # ไฟล์ที่รวม CSS ทั้งหมด
        ],
    },

    'license': 'OPL-1',
}

