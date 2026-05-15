# Copyright (C) 2015 Camptocamp SA
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import api, fields, models


class PurchaseOrderType(models.Model):
    _name = 'purchase.order.type'
    _description = 'Type of purchase order'
    _order = 'type,name'

    @api.model
    def _get_domain_sequence_id(self):
        seq_type = self.env.ref('purchase.seq_purchase_order')
        return [('code', '=', seq_type.code)]

    @api.model
    def _default_sequence_id(self):
        seq_type = self.env.ref('purchase.seq_purchase_order')
        return seq_type.id

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    description = fields.Text(string='Description', translate=True)



    payment_term_id = fields.Many2one( comodel_name='account.payment.term', string='Payment Terms')
    # incoterm_id = fields.Many2one(comodel_name='stock.incoterms', string='Incoterm')
    incoterm_id = fields.Many2one('account.incoterms', 'Incoterm', help="International Commercial Terms are a series of predefined commercial terms used in international transactions.")

    sequence = fields.Integer(default=10)

    sequence_id = fields.Many2one( comodel_name='ir.sequence', string='RFQ Sequence', copy=False)
    purchase_sequence_id = fields.Many2one( comodel_name='ir.sequence', string='PO Sequence', copy=False)
    bill_sequence_id = fields.Many2one(comodel_name='ir.sequence', string='Bill Sequence', copy=False )



    code = fields.Char(string='PO Sequence')
    invoice_code = fields.Char(string='Vendor Bill Sequence')

    tax_type = fields.Selection(
        [ ('due','Due')
        , ('undue','Undue')
        ], string='Due/Undue',default='due')

    type = fields.Selection(
        [ ('Saleable','Saleable')
        , ('Non-Saleable','Non-Saleable')
        ], string='Type',default='Saleable')


    tax_ids = fields.Many2many('account.tax', 'account_tax_purchase_rel', 'tax_id', 'po_tax', string='Taxes')


    journal_id = fields.Many2one(
        comodel_name='account.journal', string='Billing Journal',
        domain=[('type', '=', 'purchase')])
    warehouse_id = fields.Many2one(
        comodel_name='stock.warehouse', string='Warehouse')

    company_id = fields.Many2one(
        'res.company',
        related='warehouse_id.company_id', store=True, readonly=True)
    payment_term_id = fields.Many2one('account.payment.term', 'Payment Term')



    @api.depends('name', 'type')
    def name_get(self):
        result = []
        for doc in self:
            name = doc.name
            if doc.type and doc.name:
                name = '%s [%s]' % (doc.name ,doc.type)
            result.append((doc.id, name))
        return result