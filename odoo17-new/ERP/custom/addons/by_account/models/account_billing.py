from odoo import models, fields, api, _
from datetime import datetime

class AccountBilling(models.Model):
    _inherit = 'account.billing'
    


    name = fields.Char(string='Number', required=True, copy=False, readonly=True,index=True, default=lambda self: _('New'))
    receive_statement_by = fields.Char(string='Receive Statement By')
    receive_statement_date = fields.Date(string='Receive Statement Date')
    statement_response = fields.Char(string='Statement Response')
    response_remark = fields.Char(string='Contact Remark')
    statement_remark = fields.Char(string='Statement Remark')
    info_for_billing_id = fields.Many2one('account.info.for.billing', string='Info for Billing')
    billing_line_total_residual = fields.Monetary(string='Total Amount Residual', compute='_compute_billing_line_total_residual')
    total = fields.Float(string="Total", compute="_compute_total")
    
    amount_untaxed = fields.Monetary(string="Untaxed Amount", store=True, compute='_compute_amounts')
    amount_tax = fields.Monetary(string="Taxes", store=True, compute='_compute_amounts')
    amount_total = fields.Monetary(string="Total", store=True, compute='_compute_amounts')

    amount_nonvat = fields.Monetary(string="Non Vat Amount" ,default=0.0)
    contact_person = fields.Char( string="Contact Person")
    contact_phone = fields.Char( string='Phone')
    contact_email = fields.Char( string='Email')

    branch_id = fields.Many2one('res.branch', string="Branch")


    @api.depends('billing_line_ids.amount_total')
    def _compute_total(self):
        for record in self:
            record.total = sum(line.amount_total for line in record.billing_line_ids)
    

    @api.depends('billing_line_ids.amount_untaxed', 'billing_line_ids.amount_tax', 'billing_line_ids.amount_total')
    def _compute_amounts(self):
        for rec in self:
            rec.amount_untaxed = sum(line.amount_untaxed for line in rec.billing_line_ids)
            rec.amount_tax = sum(line.amount_tax for line in rec.billing_line_ids)
            rec.amount_total = sum(line.amount_total for line in rec.billing_line_ids)



    @api.onchange("date")
    def _calc_threshold_date(self):
        lastest_date = self.date
        for billing_line in self.billing_line_ids:
            if not billing_line.threshold_date:
                continue
            if billing_line.threshold_date > lastest_date:
                lastest_date = billing_line.threshold_date
                
        self.threshold_date = lastest_date




    def compute_lines_then_calc_threshold_date(self):
        super(AccountBilling, self).compute_lines()
        self._calc_threshold_date()
    
    @api.depends('billing_line_ids')
    def _compute_billing_line_total_residual(self):
        self.ensure_one()
        total = 0
        for rec in self.billing_line_ids:
            total += rec.amount_residual
        self.billing_line_total_residual = total

    def action_billing_send(self):
        '''
        This function opens a window to compose an email, with the billing template message loaded by default
        '''
        self.ensure_one()
        ir_model_data = self.env['ir.model.data']
        try:
            template_id = ir_model_data._xmlid_lookup('by_account.email_template_edi_billing2')[1]
        except ValueError:
            template_id = False
        try:    
            compose_form_id = ir_model_data._xmlid_lookup('mail.email_compose_message_wizard_form')[1]
        except ValueError:
            compose_form_id = False
        ctx = dict(self.env.context or {})
        ctx.update({
            'default_model': 'account.billing',
            'default_res_ids': self.ids,
            'default_template_id': template_id,
            'default_composition_mode': 'comment',
            'default_email_layout_xmlid': "mail.mail_notification_layout_with_responsible_signature",
            'force_email': True,
        })
        return {
            'name': _('Send by Email'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'mail.compose.message',
            'views': [(compose_form_id, 'form')],
            'view_id': compose_form_id,
            'target': 'new',
            'context': ctx,
        }


    def action_print(self):

        
        report_id = self.env.ref('by_account.jasper_report_account_billing_billing_form')

        if  self.bill_type not in ['out_invoice']:
            report_id = self.env.ref('by_account.jasper_report_account_billing_billing_form') #ใบรับวางบิล

        run_report = self.env['jasper.report'].browse(report_id.id).run_report([self.id],'pdf')
        return  run_report




class AccountBillingLine(models.Model):
    _inherit= "account.billing.line"

    amount_total = fields.Monetary(
        string="Total",
        readonly=True,
    )
    amount_residual = fields.Monetary(
        compute="_compute_amount_residual",
        store=True,
        string="Amount Due",
    )