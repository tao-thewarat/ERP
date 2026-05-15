{
    'name': "Backyard Inventory Stock Card Report",
    'summary': """
        Inventory Report with total initial, qty in, qty out,purchase return, sales return, cost(average cost), balance""",
    'version': '17.0.1.0.0',
    'author': 'Backyard',
    'license': 'LGPL-3',
    'depends': [
        'base_princ_customizations',
        'by_stock_valuation'
    ],
    'data': [
        'security/ir.model.access.csv',
        'reports/inventory_stock_card_report_views.xml',
        'wizard/inventory_stock_card_report_wizard_view.xml',
        'views/menuitems.xml',
    ],
}
