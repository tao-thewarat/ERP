# Part of Odoo. See LICENSE file for full copyright and licensing details.

import psycopg2
import re

from odoo import _, api, fields, models, registry, Command, SUPERUSER_ID
from odoo.exceptions import UserError
from odoo.tools.safe_eval import safe_eval

class IrActionsReport(models.Model):
    _inherit = 'ir.actions.report'

    @api.model
    def _get_render_actions(self, res_ids, model):
        res = super(IrActionsReport, self)._get_render_actions(res_ids, model)
        
        # ค้นหา Record ปัจจุบันที่กำลังดูอยู่
        active_records = self.env[model].browse(res_ids)
        
        # เงื่อนไข: ถ้ามีใบแจ้งหนี้ใบไหนที่ยังเป็น 'draft' ให้ซ่อนเมนูพิมพ์บางตัว
        if any(rec.state == 'draft' for rec in active_records):
            reports_to_hide = ['accounting_pdf_reports.action_report_journal_entries'] # ใส่ XML ID ของรายงาน
            
            if res.get('print'):
                res['print'] = [
                    r for r in res['print'] 
                    if r.get('xml_id') not in reports_to_hide
                ]
        
        return res

class DeliveryFreight(models.Model):
    _name = 'delivery.freight'
    _description = 'Freight Terms'
    _order = 'sequence, id'

    name = fields.Char(string='Freight Term', required=True, translate=True)
    code = fields.Char(string='Code', help="เช่น CIF, FOB, EXW")
    description = fields.Text(string='Description')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)


class DeliveryTerm(models.Model):
    _name = 'delivery.term'
    _description = "Shipping Term Condition"
    _order = 'sequence, id'

    ''' A Shipping Term and condiition
    '''

    name = fields.Char('Terms of Delivery', required=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(help="Determine the display order", default=10)
    scope = fields.Selection(
        [("sale", "Sale Order"), ("purchase", "Purchase")],
        string='Scope'
    )