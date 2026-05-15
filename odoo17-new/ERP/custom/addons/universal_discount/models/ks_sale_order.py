# -*- coding: utf-8 -*-
from datetime import datetime, timedelta
from itertools import groupby
import json
from odoo import models, fields, api
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import float_is_zero, html_keep_url, is_html_empty


class KsGlobalDiscountSales(models.Model):
    _inherit = "sale.order"

    ks_global_discount_type = fields.Selection([('percent', 'Percentage'), ('amount', 'Amount')],
                                               string='Universal Discount Type',
                                               readonly=True,
                                               states={'draft': [('readonly', False)], 'sent': [('readonly', False)]},
                                               default='percent')
    ks_global_discount_rate = fields.Float('Universal Discount',
                                           readonly=True,
                                           states={'draft': [('readonly', False)], 'sent': [('readonly', False)]})
    ks_amount_discount = fields.Monetary(string='Universal Discount', readonly=True, compute='_amount_all', store=True,
                                         track_visibility='always')
    ks_enable_discount = fields.Boolean(compute='ks_verify_discount')






    def ks_verify_discount(self):
        for rec in self:
            rec.ks_enable_discount = True

    @api.depends('order_line.price_total', 'ks_global_discount_rate', 'ks_global_discount_type')
    def _amount_all(self):
        res = super(KsGlobalDiscountSales, self)._amount_all()
        for rec in self:
            if not ('ks_global_tax_rate' in rec):
                rec.ks_calculate_discount()
        return res


    def _prepare_invoice(self):
        res = super(KsGlobalDiscountSales, self)._prepare_invoice()
        for rec in self:
            res['ks_global_discount_rate'] = rec.ks_global_discount_rate
            res['ks_global_discount_type'] = rec.ks_global_discount_type
        return res


    def ks_calculate_discount(self):
        for rec in self:
            if rec.ks_global_discount_type == "amount":
                rec.ks_amount_discount = rec.ks_global_discount_rate if rec.amount_untaxed > 0 else 0

            elif rec.ks_global_discount_type == "percent":
                if rec.ks_global_discount_rate != 0.0:
                    rec.ks_amount_discount = (rec.amount_untaxed + rec.amount_tax) * rec.ks_global_discount_rate / 100
                else:
                    rec.ks_amount_discount = 0
            elif not rec.ks_global_discount_type:
                rec.ks_amount_discount = 0
                rec.ks_global_discount_rate = 0
            rec.amount_total = rec.amount_untaxed + rec.amount_tax - rec.ks_amount_discount

    @api.constrains('ks_global_discount_rate')
    def ks_check_discount_value(self):
        if self.ks_global_discount_type == "percent":
            if self.ks_global_discount_rate > 100 or self.ks_global_discount_rate < 0:
                raise ValidationError('You cannot enter percentage value greater than 100.')
        else:
            if self.ks_global_discount_rate < 0 or self.ks_global_discount_rate > self.amount_untaxed:
                raise ValidationError(
                    'You cannot enter discount amount greater than actual cost or value lower than 0.')
            
    def _get_invoiceable_lines(self, final=False):
        """Return the invoiceable lines for order `self`."""
        down_payment_line_ids = []
        invoiceable_line_ids = []
        pending_section = None
        precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')

        for line in self.order_line:
            if line.display_type == 'line_section':
                # Only invoice the section if one of its lines is invoiceable
                pending_section = line
                continue
            if line.display_type != 'line_note' and float_is_zero(line.qty_to_invoice, precision_digits=precision):
                continue
            if line.qty_to_invoice > 0 or (line.qty_to_invoice < 0 and final) or line.display_type == 'line_note':
                if line.is_downpayment:
                    # Keep down payment lines separately, to put them together
                    # at the end of the invoice, in a specific dedicated section.
                    down_payment_line_ids.append(line.id)
                    continue
                if pending_section:
                    invoiceable_line_ids.append(pending_section.id)
                    pending_section = None
                invoiceable_line_ids.append(line.id)

        return self.env['sale.order.line'].browse(invoiceable_line_ids + down_payment_line_ids)

    def _create_invoices(self, grouped=False, final=False, date=None):

        if not self.env['account.move'].check_access_rights('create', False):
            try:
                self.check_access_rights('write')
                self.check_access_rule('write')
            except AccessError:
                return self.env['account.move']

        # 1) Create invoices.
        invoice_vals_list = []
        invoice_item_sequence = 0 # Incremental sequencing to keep the lines order on the invoice.
        for order in self:
            order = order.with_company(order.company_id)
            current_section_vals = None
            down_payments = order.env['sale.order.line']

            invoice_vals = order._prepare_invoice()
            invoiceable_lines = order._get_invoiceable_lines(final)

            if not any(not line.display_type for line in invoiceable_lines):
                continue

            invoice_line_vals = []
            down_payment_section_added = False
            for line in invoiceable_lines:
                if not down_payment_section_added and line.is_downpayment:
                    # Create a dedicated section for the down payments
                    # (put at the end of the invoiceable_lines)
                    invoice_line_vals.append(
                        (0, 0, order._prepare_down_payment_section_line(
                            sequence=invoice_item_sequence,
                        )),
                    )
                    down_payment_section_added = True
                    invoice_item_sequence += 1
                invoice_line_vals.append(
                    (0, 0, line._prepare_invoice_line(
                        sequence=invoice_item_sequence,
                    )),
                )
                invoice_item_sequence += 1

            invoice_vals['invoice_line_ids'] += invoice_line_vals
            invoice_vals_list.append(invoice_vals)

        if not invoice_vals_list:
            raise self._nothing_to_invoice_error()

        # 2) Manage 'grouped' parameter: group by (partner_id, currency_id).
        if not grouped:
            new_invoice_vals_list = []
            invoice_grouping_keys = self._get_invoice_grouping_keys()
            invoice_vals_list = sorted(
                invoice_vals_list,
                key=lambda x: [
                    x.get(grouping_key) for grouping_key in invoice_grouping_keys
                ]
            )
            for grouping_keys, invoices in groupby(invoice_vals_list, key=lambda x: [x.get(grouping_key) for grouping_key in invoice_grouping_keys]):
                origins = set()
                payment_refs = set()
                refs = set()
                ref_invoice_vals = None
                for invoice_vals in invoices:
                    if not ref_invoice_vals:
                        ref_invoice_vals = invoice_vals
                    else:
                        ref_invoice_vals['invoice_line_ids'] += invoice_vals['invoice_line_ids']
                    origins.add(invoice_vals['invoice_origin'])
                    payment_refs.add(invoice_vals['payment_reference'])
                    refs.add(invoice_vals['ref'])
                ref_invoice_vals.update({
                    'ref': ', '.join(refs)[:2000],
                    'invoice_origin': ', '.join(origins),
                    'payment_reference': len(payment_refs) == 1 and payment_refs.pop() or False,
                })
                new_invoice_vals_list.append(ref_invoice_vals)
            invoice_vals_list = new_invoice_vals_list

        if len(invoice_vals_list) < len(self):
            SaleOrderLine = self.env['sale.order.line']
            for invoice in invoice_vals_list:
                sequence = 1
                for line in invoice['invoice_line_ids']:
                    line[2]['sequence'] = SaleOrderLine._get_invoice_line_sequence(new=sequence, old=line[2]['sequence'])
                    sequence += 1

        moves = self.env['account.move'].sudo().with_context(check_move_validity=False,default_move_type='out_invoice').create(invoice_vals_list)

        if final:
            moves.sudo().filtered(lambda m: m.amount_total < 0).action_switch_invoice_into_refund_credit_note()
        for move in moves:
            move.message_post_with_view('mail.message_origin_link',
                values={'self': move, 'origin': move.line_ids.mapped('sale_line_ids.order_id')},
                subtype_id=self.env.ref('mail.mt_note').id
            )
        return moves
    
    # # def _create_invoicesXXXXX(self, grouped=False, final=False, date=None):
    # #     invoice = super(KsGlobalDiscountSales, self).with_context(check_move_validity=False)._create_invoice(order, so_line, amount)
    # #     if invoice:
    # #         invoice['ks_global_discount_rate'] = order.ks_global_discount_rate
    # #         invoice['ks_global_discount_type'] = order.ks_global_discount_type


    # #         line = invoice.mapped('line_ids')
    # #         line._onchange_price_subtotal()

    # #         invoice.ks_calculate_discount()
   
    # #     return invoice


    def _prepare_invoice(self):
        res = super(KsGlobalDiscountSales, self)._prepare_invoice()
        for rec in self:
            res['ks_global_discount_rate'] = rec.ks_global_discount_rate
            res['ks_global_discount_type'] = rec.ks_global_discount_type

            # res['forward_rate'] = rec.fwd_rate
            # res['currency_rate'] = rec.currency_rate
            # res['currency_rate_invert'] = rec.currency_rate_invert


            res['discount_fix'] = rec.discount_fix
            res['discount_percent'] = rec.discount_percent
            res['discount_amount'] = rec.discount_amount
            res['discount_total'] = rec.discount_total
            res['after_discount'] = rec.after_discount

            # res['sale_id'] = rec.id
            # res['invoice_policy'] = rec.invoice_policy or False     
   
            # res['project_id'] = rec.project_id.id or False 
            # res['department_id'] = rec.department_id.id or False
            # res['branch_id'] = rec.branch_id.id or False      
   
        sale_orders = self.env['sale.order'].browse(self._context.get('active_ids', []))
        if len(sale_orders) > 1 :
            res['ks_global_discount_rate'] = 0.0
            res['ks_global_discount_type'] = 0.0

            res['discount_fix'] = 0.0
            res['discount_percent'] = 0.0
            res['discount_amount'] = 0.0
            res['discount_total'] = 0.0





        return res


    def xaction_preview_report_sale_order(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'target': 'self',
            'url': self.get_portal_url(),
        }



    def action_preview_jasper_sale_order(self):


        run_report = self.env['jasper.report'].browse(1).run_report([self.id],'pdf')
        # # act = {
        # #     'type': 'ir.actions.act_window',
        # #     'res_model': 'wizard.employee.report',
        # #     'view_mode': 'form',
        # #     'target': 'new',
        # #     'res_id': self.id
        # # }
        return  run_report
    
    def action_preview_sale_order(self):
        # alias_domain = self.env['ir.config_parameter'].sudo().get_param('web.report.url')
        company = self.env.company
        alias_domain = company.jasperserv

        default_report = self._context.get('default_report')

        # files = self.file_type

        if not alias_domain:
            raise ValidationError(_('alias_domain company.jasperserv'))
        client_action = {'type': 'ir.actions.act_url',
                         'name': default_report,
                         'target': 'current',
                         'url': alias_domain + '/sale/sale_order&IDS=%7B' + str(self.id) + '%7D&output=pdf',
                         }
        return client_action

    def generate_report(self):
        # # # # # company = self.env.user.company_id
        # # # # # alias_domain = company.jasperserv
        # # # # # context = dict(self._context or {})
        # # # # # active_ids = context.get('active_ids', []) or []

        # # # # # active_model = context.get('active_model', []) or []

        # # # # # # parm = ','.join(map(str, active_ids)) 
        # # # # # # if active_ids == []:
        # # # # # #     parm= str(self.id)

        # # # # # parm= str(self.id)  # jasper  จะ where  โดยใช้ wz.id


        # # # # # if not alias_domain:
        # # # # #     raise UserError(_('alias_domain'))
        # # # # # url = alias_domain + '/prod/crm/crm_by_lead&IDS=%7B' + parm + '%7D&output=' + self.print_format
        # # # # # if self.report_type == 'by_lead':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_by_lead&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_emp':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/sale/crm_by_emp&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_newbie':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_by_first_order&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_due':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_by_due&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_topic':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_by_topic&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_subject':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_by_subject&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_reminder':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/crm/crm_reminder&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_write_date':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/sale/crm_by_prod&IDS=%7B' + parm + '%7D&output=' + self.print_format

        # # # # # elif self.report_type == 'by_cancel_date':
        # # # # #     # self.env.cr.execute("select loop_move_stock_line(%s)" % self.id)
        # # # # #     url = alias_domain + '/prod/sale/crm_by_prod&IDS=%7B' + parm + '%7D&output=' + self.print_format
        # # # # # else:
        # # # # #     url = alias_domain + '/prod/crm/crm_at_date&IDS=%7B' + parm + '%7D&output=' + self.print_format




        # # # # # context = dict(self._context or {})
        # # # # # active_ids = context.get('active_ids', []) or []
        # # # # # parm = ','.join(map(str, active_ids)) 
        # # # # # if active_ids == []:
        # # # # #     parm= '[%d]' % self.id
        # # # # # report_id = False
        # # # # # if self.target_move == 'by_1':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_1')
        # # # # # elif self.target_move == 'by_2':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_2')
        # # # # # elif self.target_move == 'by_3':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_3')
        # # # # # if self.target_move == 'by_4':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_4')
        # # # # # elif self.target_move == 'by_5':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_5')
        # # # # # elif self.target_move == 'by_6':
        # # # # #     report_id = self.env.ref('oi_account_report.report_pos_6')
        # # # # # # else:
        # # # # # #     report_id = self.env.ref('oi_account_report.report_pos_0')

        # # # # # if not report_id:
        # # # # #     raise UserError(_('Report ID is null'))
        
        # # # # # self.report_id = report_id.id

        report_ids = self.env['jasper.report'].search([('report_path','=','/prod/sale/so')])
        report_id = report_ids[0]
        
        action=self.env['jasper.report'].browse(report_id.id).run_report([self.id])


        return action
