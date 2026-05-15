from odoo import api, models

class ReportChequeBayPrint(models.AbstractModel):
    _name = "report.account_check_printing_report_base.report_cheque_bay"
    _inherit = "report.account_check_printing_report_base.report_check_base"
    _description = "Report Cheque - Print Cheque (BAY)"
