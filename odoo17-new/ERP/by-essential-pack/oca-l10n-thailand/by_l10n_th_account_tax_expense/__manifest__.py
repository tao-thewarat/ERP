{
    'name': 'BY Thai Localization - Expense Tax',
    'version': '17.0.0.0.1',
    'author': 'Backyard',
    'license': 'OPL-1',
    'website': 'https://www.backyard.in.th',
    'category': 'Localization / Accounting',
    'depends': [
        'base_princ_customizations', 
        'by_l10n_th_account_tax',
        'l10n_th_account_tax_expense'
    ],
    'data': ['views/hr_expense_view.xml'],
    'installable': True,
    'maintainers': ['Backyard'],
}
