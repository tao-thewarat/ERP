# Copyright 2017 ACSONE SA/NV (<http://acsone.eu>)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
{
    "name": "Manufacturing Process Costing",
    "summary": """
        Module introducing a state field on product template""",
    "author": "ACSONE SA/NV, Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/product-attribute",
    "category": "Manufacturing",
    "version": "17.0.1.0.0",
    "license": "AGPL-3",
    "depends": ["sale_management", "mrp"],
    "data": [
        'security/ir.model.access.csv',
        'views/custom_bom_view.xml',
        'views/config.xml',
        # # 'report/mrp_costing_report.xml',
        # # 'report/mrp_bom_report_view.xml',
        # # 'report/mrp_production_report_view.xml',
    ],
    "application": False,
    "maintainers": ["kitlce"],
}
