from odoo import fields, models, api


class StockPicking(models.Model):

    _inherit = 'stock.picking'


    def action_print_picking(self):

        report_id = self.env.ref('by_purchase.jasper_report_purchase_receipt_form')
        if self.picking_type_id.code == 'outgoing':
            report_id = self.env.ref('by_sale.jasper_report_sale_delivery_form')

        run_report = self.env['jasper.report'].browse(report_id.id).run_report([self.id],'pdf')
        return  run_report

