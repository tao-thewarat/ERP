# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
from datetime import *


class AccountCreateNewTaxVoucher(models.TransientModel):
    _name = "account.create.new.tax.voucher"
    _description = "Create New Tax Voucher"

    def _get_id(self):
        return self._context.get('action_id')

    def _get_date(self):
        medel = self.env[self._context.get('active_model')].browse(self._context.get('action_id'))
        date = medel.date
        return date

    def _get_text(self):
        voucher = self.env[self._context.get('active_model')].browse(self._context.get('action_id'))
        tax = self.env['account.tax.line'].search([('voucher_id', '=', voucher.id)])
        taxs_no =''
        ref = ''
        for taxs in tax:
            if taxs.tax_group =='vat':
                if taxs.type_tax_use=='sale':
                    taxs_no = taxs.ref
                elif taxs.type_tax_use=='purchase':
                    raise UserError(_('Cannot Create New Tax Invoice for Purchase'))
        ref = 'Create for replacing invoice tax no %s'%(taxs_no)
        return ref

    voucher_id = fields.Many2one('account.voucher',string="Old Voucher",default = _get_id,required=True,readonly=True)
    date = fields.Date(string='Date Invoice', default=_get_date, required=True,readonly=True)
    description = fields.Char('Description', copy=False ,default = _get_text)
    type = fields.Selection([('sale', 'Sale'),('purchase', 'Purchase')],default='sale', string='Type')

    @api.multi
    def compute_create_new_Tax(self, mode='sale'):
        xml_id = False

        for form in self:
            created_inv = []
            description = False
            for inv in form.voucher_id:
                if inv.state in ['draft', 'cancel']:
                    raise UserError(_('Cannot Create New Tax Invoice for state the draft/cancelled invoice.'))
                if not inv.vat_lines and not inv.wht_lines:
                    raise UserError(_('Cannot Create New Tax Invoice !'))

                ds = datetime.strptime(inv.date, "%Y-%m-%d")
                da = datetime.strptime(form.date, "%Y-%m-%d")
                if ds.month < da.month:
                    if ds < da:
                        raise UserError(_('Cannot Create New Tax Invoice for Last month'))
                description = form.description or inv.name
                create_tax = inv.create_tax(form.date, form.date, description, inv.journal_id.id, type=mode)

                created_inv.append(create_tax.id)
                taxs = self.env['account.tax.line'].search([('voucher_id', '=', create_tax.id)])
                my_list = []
                for tax in taxs:
                    my_list.append(tax.tax_id.id)
                    #tax_id = my_list.append(tax.tax_id.id)

                for line in create_tax.line_ids:
                    line.update({'tax_ids': [[6,False, my_list]]})

            xml_id = "account_voucher.action_sale_receipt"
        if xml_id:
            result = self.env.ref(xml_id).read()[0]
            invoice_domain = safe_eval(result['domain'])
            invoice_domain.append(('id', 'in', created_inv))
            result['domain'] = invoice_domain
            return result
        return True

