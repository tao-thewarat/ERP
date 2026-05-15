# -*- coding: utf-8 -*-
{
    'name': 'Logistics Route',
    'version': '1.1',
    'category': 'Manufacturing/Manufacturing',
    'summary': 'Analytic accounting in Manufacturing',
    'description': """
Analytic Accounting in MRP
==========================

* Cost structure Logistic
""",
    'depends': ['sale_management', 'stock', 'fleet' ,'by_sale'] ,
    'license': 'LGPL-3',
    'data': [
        'security/ir.model.access.csv',
        # 'security/by_mrp_security.xml',
        'views/route_view.xml',
        'views/logistic_view.xml',
        # 'reports/mrp_report_views.xml',
        ],
    'installable': True,
    'auto_install': True,
    # 'assets': {
    #     'web.report_assets_common': [
    #         'by_mrp/static/src/scss/cost_structure_report.scss',
    #     ],
    # }
}
