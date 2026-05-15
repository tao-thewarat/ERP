from odoo import models

class AccountPaymentWithholdingTaxMovePartnerXlsx(models.AbstractModel):
    _name = 'report.by_l10n_th_account_tax.payment_wht_move_partner_xlsx'
    _inherit = 'report.report_xlsx.abstract'

    headers = [
        'partner_vendor_title.id',
        'partner_vendor_title',
        'partner_vendor_firstname',
        'partner_vendor_lastname',
        'partner_vendor_name_company',
        'partner_vendor_vat',
        'partner_vendor_branch',
        'partner_vendor_address_street',
        'partner_vendor_address_street2',
        'partner_vendor_address_zip',
        'partner_vendor_address_city',
        'partner_vendor_address_state_id.id',
        'partner_vendor_address_state_id',
        'partner_vendor_address_country_id.id',
        'partner_vendor_address_country_id',
    ]

    def generate_xlsx_report(self, workbook, data, payments):
        for payment in payments:
            report_name = payment.name
            sheet = workbook.add_worksheet(report_name[:31])
            for i, header in enumerate(self.headers):
                sheet.write(0, i, header)
            for i, wht_move in enumerate(payments.wht_move_ids):
                sheet.write(i + 1, 0, wht_move.partner_vendor_title.id or '')
                sheet.write(i + 1, 1, wht_move.partner_vendor_title.name or '')
                sheet.write(i + 1, 2, wht_move.partner_vendor_firstname or '')
                sheet.write(i + 1, 3, wht_move.partner_vendor_lastname or '')
                sheet.write(i + 1, 4, wht_move.partner_vendor_name_company or '')
                sheet.write(i + 1, 5, wht_move.partner_vendor_vat or '')
                sheet.write(i + 1, 6, wht_move.partner_vendor_branch or '')
                sheet.write(i + 1, 7, wht_move.partner_vendor_address_street or '')
                sheet.write(i + 1, 8, wht_move.partner_vendor_address_street2 or '')
                sheet.write(i + 1, 9, wht_move.partner_vendor_address_zip or '')
                sheet.write(i + 1, 10, wht_move.partner_vendor_address_city or '')
                sheet.write(i + 1, 11, wht_move.partner_vendor_address_state_id.id or '')
                sheet.write(i + 1, 12, wht_move.partner_vendor_address_state_id.name or '')
                sheet.write(i + 1, 13, wht_move.partner_vendor_address_country_id.id or '')
                sheet.write(i + 1, 14, wht_move.partner_vendor_address_country_id.name or '')