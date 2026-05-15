# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError


class AccountInvoiceRefund(models.TransientModel):
    _inherit = "account.invoice.refund"
    _description = "Refund"

    @api.model
    def _get_btn_type(self):
        return self._context.get("btn_type")

    @api.model
    def _get_model(self):
        model = 'invoice'
        if self._context.get("active_model") == 'account.voucher':
            model= 'voucher'
        return model

    date_invoice = fields.Date(string='Refund/Charge Date', default=fields.Date.context_today, required=True)
    filter_refund_credit_note = fields.Selection([('refund', 'Create a draft credit note'),
                                      ('cancel', 'Cancel: create credit note and reconcile'),
                                      ('modify', 'Modify: create credit note, reconcile and create a new draft invoice')],
        default='refund', string='Credit Note Method', required=True, help='Refund base on this type. You can not Modify and Cancel if the invoice is already reconciled')
    #filter_refund_debit_note = fields.Selection([('debit_note', 'Create a draft debit note'),
                                      #('cancel', 'Cancel: create debit note and reconcile'),
                                      #('modify', 'Modify: create debit note, reconcile and create a new draft invoice')],
        #default='debit_note', string='Debit Note Method', required=True, help='Refund base on this type. You can not Modify and Cancel if the invoice is already reconciled')
    #filter_refund_credit_note = fields.Selection([('refund', 'Create a draft credit note')],
        #default='refund', string='Credit Note Method', required=True,
        #help='Refund base on this type. You can not Modify and Cancel if the invoice is already reconciled')
    filter_refund_debit_note = fields.Selection([('charge', 'Create a draft debit note')],
        default='charge', string='Debit Note Method', required=True,
        help='Refund base on this type. You can not Modify and Cancel if the invoice is already reconciled')
    btn_type = fields.Selection([('charge', 'Debit note'),
                                  ('refund', 'Credit Note')],
                                default=_get_btn_type, string='Btn Type')
    type_model = fields.Selection([('invoice', 'Invoice'),
                                    ('voucher', 'Voucher')],
                                default=_get_model, string='Type')

    @api.multi
    def compute_refund(self, mode='refund'):
        inv_obj = self.env['account.invoice']
        inv_tax_obj = self.env['account.invoice.tax']
        inv_line_obj = self.env['account.invoice.line']
        context = dict(self._context or {})
        xml_id = False

        for form in self:
            created_inv = []
            date = False
            description = False
            for inv in inv_obj.browse(context.get('active_ids')):
                if inv.state in ['draft', 'cancel']:
                    raise UserError(_('Cannot create credit note for the draft/cancelled invoice.'))
                if inv.reconciled and mode in ('cancel', 'modify'):
                    raise UserError(_('Cannot create a credit note for the invoice which is already reconciled, invoice should be unreconciled first, then only you can add credit note for this invoice.'))

                date = form.date or False
                description = form.description or inv.name

                refund = inv.refund(form.date_invoice, date, description, inv.journal_id.id, refund_type=mode)

                created_inv.append(refund.id)
                if mode in ('cancel', 'modify'):
                    movelines = inv.move_id.line_ids
                    to_reconcile_ids = {}
                    to_reconcile_lines = self.env['account.move.line']
                    for line in movelines:
                        if line.account_id.id == inv.account_id.id:
                            to_reconcile_lines += line
                            to_reconcile_ids.setdefault(line.account_id.id, []).append(line.id)
                        if line.reconciled:
                            line.remove_move_reconcile()
                    refund.action_invoice_open()
                    for tmpline in refund.move_id.line_ids:
                        if tmpline.account_id.id == inv.account_id.id:
                            to_reconcile_lines += tmpline
                    to_reconcile_lines.filtered(lambda l: l.reconciled == False).reconcile()
                    if mode == 'modify':
                        invoice = inv.read(inv_obj._get_refund_modify_read_fields())
                        invoice = invoice[0]
                        del invoice['id']
                        invoice_lines = inv_line_obj.browse(invoice['invoice_line_ids'])
                        invoice_lines = inv_obj.with_context(mode='modify')._refund_cleanup_lines(invoice_lines)
                        tax_lines = inv_tax_obj.browse(invoice['tax_line_ids'])
                        tax_lines = inv_obj._refund_cleanup_lines(tax_lines)
                        invoice.update({
                            'type': inv.type,
                            'date_invoice': form.date_invoice,
                            'state': 'draft',
                            'number': False,
                            'invoice_line_ids': invoice_lines,
                            'tax_line_ids': tax_lines,
                            'date': date,
                            'origin': inv.origin,
                            'fiscal_position_id': inv.fiscal_position_id.id,
                        })
                        for field in inv_obj._get_refund_common_fields():
                            if inv_obj._fields[field].type == 'many2one':
                                invoice[field] = invoice[field] and invoice[field][0]
                            else:
                                invoice[field] = invoice[field] or False
                        inv_refund = inv_obj.create(invoice)
                        inv_refund.compute_taxes()
                        if inv_refund.payment_term_id.id:
                            inv_refund._onchange_payment_term_date_invoice()
                        created_inv.append(inv_refund.id)

                #xml_id = inv.type == 'out_invoice' and mode == 'credit_note' and 'account.action_invoice_out_refund' or \
                         #inv.type == 'out_invoice' and mode == 'debit_note' and 'ac_account_thai.action_invoice_customer_debit_notes' or \
                         #inv.type == 'in_invoice' and mode == 'credit_note' and 'account.action_invoice_in_refund' or \
                         #inv.type == 'in_invoice' and mode == 'debit_note' and 'ac_account_thai.action_invoice_vendor_debit_notes' or \
                         #inv.type == 'out_refund' and 'account.action_invoice_tree1' or \
                         #inv.type == 'in_refund' and 'account.action_invoice_tree2'

                xml_id = "account.action_invoice_out_refund"
                # customer credit note
                if inv.type.startswith('out') and mode in ('refund','credit_note','cancel', 'modify'):
                    xml_id = "account.action_invoice_out_refund"
                # customer debit note
                elif inv.type.startswith('out') and mode in ('charge','debit_note'):
                    xml_id = "ac_account_thai.action_invoice_customer_debit_notes"
                # vendor credit note
                elif inv.type.startswith('in') and mode in ('refund','credit_note','cancel', 'modify'):
                    xml_id = "account.action_invoice_in_refund"
                # vendor debit note
                elif inv.type.startswith('in') and mode in ('charge','debit_note'):
                    xml_id = "ac_account_thai.action_invoice_vendor_debit_notes"
                elif inv.type == 'out_refund':
                    xml_id = "account.action_invoice_tree1"
                elif inv.type == 'in_refund':
                    xml_id = "account.action_invoice_tree2"

                # Put the reason in the chatter
                subject = _("Refund")
                body = description
                refund.message_post(body=body, subject=subject)
        if xml_id:
            result = self.env.ref(xml_id).read()[0]
            invoice_domain = safe_eval(result['domain'])
            invoice_domain.append(('id', 'in', created_inv))
            result['domain'] = invoice_domain
            return result
        return True


    @api.multi
    def compute_refund_voucher(self, mode='refund'):
        inv_obj = self.env['account.voucher']
        context = dict(self._context or {})
        xml_id = False

        for form in self:
            created_inv = []
            date = False
            description = False
            for inv in inv_obj.browse(context.get('active_ids')):
                if inv.state in ['draft', 'cancel']:
                    raise UserError(_('Cannot create credit note for the draft/cancelled invoice.'))

                date = form.date or False
                description =  inv.name

                refund = inv.refund(form.date_invoice, date, description, inv.journal_id.id, refund_type=mode)

                created_inv.append(refund.id)

                xml_id = "account.action_invoice_out_refund"
                if inv.voucher_type == 'sele' and mode in ('refund','credit_note','cancel', 'modify'):
                    xml_id = "account.action_invoice_out_refund"
                elif inv.voucher_type == 'purchase' and mode in ('refund','credit_note','cancel', 'modify'):
                    xml_id = "account.action_invoice_in_refund"

                subject = _("Refund")
                body = description
                refund.message_post(body=body, subject=subject)
        if xml_id:
            result = self.env.ref(xml_id).read()[0]
            invoice_domain = safe_eval(result['domain'])
            invoice_domain.append(('id', 'in', created_inv))
            result['domain'] = invoice_domain
            return result
        return True

    @api.multi
    def invoice_refund(self):
        if self.btn_type == 'refund':
            data_refund = self.read(['filter_refund_credit_note'])[0]['filter_refund_credit_note']
        else:
            data_refund = self.read(['filter_refund_debit_note'])[0]['filter_refund_debit_note']
        if self._context.get("active_model") == 'account.voucher':
            return self.compute_refund_voucher(data_refund)
        return self.compute_refund(data_refund)
