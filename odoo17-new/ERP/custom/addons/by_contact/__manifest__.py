{
    'name': 'Backyard Contacts',
    'summary': 'Customized Contacts',
    'description': """
      Customized Contacts
    """,
    'author': 'Backyard',
    'website': 'https://www.backyard.in.th',
    'category': 'Sale',
    'version': '0.0.1',
    'license': 'OPL-1',
    'depends': [
        'base_princ_customizations', 
        'base',
        'web',
        # 'l10n_th_partner',
        'contacts',
        'purchase',
        'pways_partner_category'
    ],
    'data': [
        'views/res_company_views.xml',
        'views/res_bank_views.xml',
        'views/res_partner_views.xml',
        'views/contact_menu_views.xml',
        'views/purchase_menu_views.xml',
        'views/res_company_group_views.xml',
        'views/res_partner_edi_information_view.xml',
        'security/ir.model.access.csv'
    ],
    'assets': {
        'web.assets_backend': [
            'by_contact/static/src/webclient/**/*',
        ],
    },
    'application': False,
    'installable': True,
}
