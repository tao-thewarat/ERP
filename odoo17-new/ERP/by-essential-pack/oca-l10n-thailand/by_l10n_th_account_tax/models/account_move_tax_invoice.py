from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)


class AccountMoveTaxInvoice(models.Model):
    _inherit = ['account.move.tax.invoice']

    choose_print_partner_id = fields.Many2one('res.partner', string='Choose Payment To')

    print_partner_address_street = fields.Char('Street')
    print_partner_address_street2 = fields.Char('Street2')
    print_partner_address_zip = fields.Char('Zip')
    print_partner_address_city = fields.Char('City')
    print_partner_address_state_id = fields.Many2one('res.country.state', string='State')
    print_partner_address_country_id = fields.Many2one('res.country', string='Country')

    print_partner_display_name = fields.Char('Vendor Display Name')

    print_partner_vat_code = fields.Char('Tax ID')
    print_partner_tax_branch = fields.Char('Tax Branch')

    claim_value = fields.Monetary(string='Claim', compute='_compute_tax_base_amount',
                                  store=True, readonly=False, currency_field='company_currency_id')
    non_claim_value = fields.Monetary(string='Non - Claim', compute='_compute_tax_base_amount',
                                      store=True, readonly=False, currency_field='company_currency_id')
    claim_vat_value = fields.Monetary(string='Vat Claim', compute='_compute_balance',
                                      store=True, readonly=False, currency_field='company_currency_id')
    non_claim_vat_value = fields.Monetary(string='Vat Non - Claim', compute='_compute_balance',
                                          store=True, readonly=False, currency_field='company_currency_id')

    @api.model
    def create(self, vals):
        try:
            modified_vals = self._modified_print_partner_address(vals)
            res = super(AccountMoveTaxInvoice, self).create(modified_vals)
            res._onchange_tax_base_amount()
            res._onchange_balance()
            res._sync_tax_invoice_details()
            return res
        except Exception as e:
            _logger.error("Error creating AccountMoveTaxInvoice: %s", e)
            raise

    def write(self, vals):
        try:
            modified_invoice_type_vals = self._modified_print_partner_address(vals)
            res = super(AccountMoveTaxInvoice, self).write(modified_invoice_type_vals)
            self._sync_tax_invoice_details()
            return res
        except Exception as e:
            _logger.error("Error updating AccountMoveTaxInvoice: %s", e)
            raise

    def _sync_tax_invoice_details(self):
        for record in self:
             if record.move_id:
                if record.move_id.bill_no and not record.tax_invoice_number:
                    record.tax_invoice_number = record.move_id.bill_no
                    
                if record.move_id.invoice_date and not record.tax_invoice_date:
                    record.tax_invoice_date = record.move_id.invoice_date
    
    def _compute_display_name(self):
        for move_tax_invoice in self:
            move_tax_invoice.display_name = move_tax_invoice.tax_invoice_number
            
    def _modified_print_partner_address(self,vals):
        try:
            if vals.get('partner_id'):
                partner = self.env['res.partner'].browse(vals.get('partner_id'))
                vals.update({
                    'choose_print_partner_id': partner.id,
                    'print_partner_display_name': partner.complete_name,
                    'print_partner_address_street': partner.street if partner.street else '',
                    'print_partner_address_street2': partner.street2 if partner.street2 else '',
                    'print_partner_address_zip': partner.zip if partner.zip else '',
                    'print_partner_address_city': partner.city if partner.city else '',
                    'print_partner_address_state_id': partner.state_id.id if partner.state_id else False,
                    'print_partner_address_country_id': partner.country_id.id if partner.country_id else False,
                    'print_partner_tax_branch': partner.branch,
                    'print_partner_vat_code': partner.vat
                })
        except Exception as e:
            _logger.error("Error updating print partner address to AccountMoveTaxInvoice: %s", e)
            raise

        return vals

    # onchange tax_base_amount
    @api.onchange('tax_base_amount')
    def _onchange_tax_base_amount(self):
        self._compute_tax_base_amount()

    # onchange balance
    @api.onchange('balance')
    def _onchange_balance(self):
        self._compute_balance()

    @api.depends('tax_base_amount')
    def _compute_tax_base_amount(self):
        for rec in self:
            if rec.tax_line_id.allocation_of_input_tax:
                rec.claim_value = rec.tax_base_amount * (rec.tax_line_id.claim / 100)
                rec.non_claim_value = rec.tax_base_amount * (rec.tax_line_id.non_claim / 100)
            else:
                rec.claim_value = 0.0
                rec.non_claim_value = 0.0
                rec.claim_vat_value = 0.0
                rec.non_claim_vat_value = 0.0

    @api.depends('balance')
    def _compute_balance(self):
        for rec in self:
            if rec.tax_line_id.allocation_of_input_tax:
                # Calculate using the formula:
                # VatClaim = Tax Amount
                # NonVatClaim = (%NonClaim * VatClaim) / %Claim
                rec.claim_vat_value = rec.balance
                rec.non_claim_vat_value = ((rec.tax_line_id.non_claim / 100) * rec.claim_vat_value) / (rec.tax_line_id.claim / 100)
            else:
                rec.claim_value = 0.0
                rec.non_claim_value = 0.0
                rec.claim_vat_value = 0.0
                rec.non_claim_vat_value = 0.0

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        # Propagate the partner_id to choose_print_partner
        self.choose_print_partner_id = self.partner_id

    @api.onchange('choose_print_partner_id')
    def _onchange_print_partner_id(self):

        for rec in self:
            # Partner's name
            rec.print_partner_display_name = rec.choose_print_partner_id.complete_name

            # Partner's address
            rec.print_partner_address_street = rec.choose_print_partner_id.street if rec.choose_print_partner_id.street else ''
            rec.print_partner_address_street2 = rec.choose_print_partner_id.street2 if rec.choose_print_partner_id.street2 else ''
            rec.print_partner_address_zip = rec.choose_print_partner_id.zip if rec.choose_print_partner_id.zip else ''
            rec.print_partner_address_city = rec.choose_print_partner_id.city if rec.choose_print_partner_id.city else ''
            rec.print_partner_address_state_id = rec.choose_print_partner_id.state_id if rec.choose_print_partner_id.state_id else ''
            rec.print_partner_address_country_id = rec.choose_print_partner_id.country_id if rec.choose_print_partner_id.country_id else ''

            # Partner's tax information
            rec.print_partner_tax_branch = rec.choose_print_partner_id.branch
            rec.print_partner_vat_code = rec.choose_print_partner_id.vat
            
    def action_open_tax_invoice(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Tax Invoice',
            'view_mode': 'form',
            'res_model': 'account.move.tax.invoice',
            'res_id': self.id,
            'target': 'current',
        }
