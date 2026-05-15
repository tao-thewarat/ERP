{
    'name': 'BY Assets - Asset Number QR',
    'version': '17.0.1.0.0',
    'license': 'OPL-1',
    'website': 'https://www.backyard.in.th',
    'author': 'Backyard',
    'depends': [
        'base_princ_customizations',
        'account_asset_management', 
        'account_asset_number',
        'report_wkhtmltopdf_param',
    ],
    'category': 'Accounting & Finance',
    'data': [
        'data/paperformat.xml',
        'report/account_asset_number_report.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'by_account_asset_number/static/css/by_account_asset_number.css',  # Load CSS for backend views
        ],
        'web.assets_frontend': [
            'by_account_asset_number/static/css/by_account_asset_number.css',  # Load CSS for website frontend views
        ],
        'web.report_assets_common': [
            'by_account_asset_number/static/css/by_account_asset_number.css',  # Load the custom CSS file for reports
        ],
    }
}
