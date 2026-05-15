# -*- coding: utf-8 -*-

import math
from odoo import api, fields, models, _
from odoo.tools.float_utils import float_round as round, float_compare
from odoo.exceptions import UserError, ValidationError

TYPE_TAXES = [
        ('vat', 'VAT'), 
        ('wht', 'WHT'),
        ('PND1', 'PND1'),
        ('PND2', 'PND2'),
        ('PND3', 'PND3'),
        ('PND53', 'PND53'), 
        ('other', 'Other')]
class AccountTax(models.Model):
    _inherit = "account.tax"

    # Fields
    # sequence_id = fields.Many2one('ir.sequence', string='Entry Sequence',
    #     help="This field contains the information related to the numbering of Without.", required=True, copy=False)
    tax_group = fields.Selection(related='tax_group_id.tax_type', string='Tax Type', selection=TYPE_TAXES, readonly=True, store=True, index=True)
    amortized_tax_id = fields.Many2one('account.tax', string='Amortized Tax', index=True)

    wht_payment_method = fields.Selection([('pm1', '(1) With holding tax'),
                                     ('pm2', '(2) Forever'),
                                     ('pm3', '(3) Once'),
                                     ('pm4', '(4) Other'),
                                     ], string='WHT Method', default='pm1')


    def get_grouping_key(self, invoice_tax_val):
        self.ensure_one()
        # return str(invoice_tax_val['tax_id']) + '-' + str(invoice_tax_val['account_id']) + '-' + str(invoice_tax_val['analytic_account_id'])
        return str(invoice_tax_val['tax_id']) + '-' + str(invoice_tax_val['account_id'])




    def _compute_amount_total(self, base_amount, price_unit, quantity=1.0, product=None, partner=None):
        """ Returns the amount of a single tax. base_amount is the actual amount on which the tax is applied, which is
            price_unit * quantity eventually affected by previous taxes (if tax is include_base_amount XOR price_include)
        """
        self.ensure_one()
        if self.amount_type == 'fixed':
            if base_amount:
                return math.copysign(quantity, base_amount) * self.amount
            else:
                return quantity * self.amount
        if (self.amount_type == 'percent' and not self.price_include) or (self.amount_type == 'division' and self.price_include):
            return base_amount * self.amount / 100
        if self.amount_type == 'percent' and self.price_include:
            return base_amount * self.amount / 100
            #return base_amount - (base_amount / (1 + self.amount / 100))
        if self.amount_type == 'division' and not self.price_include:
            return base_amount / (1 - self.amount / 100) - base_amount


    def compute_allX(self, price_unit, currency=None, quantity=1.0, product=None, partner=None,invoice = None):
        res = super(AccountTax, self).compute_all(price_unit, currency=None, quantity=1.0, product=None, partner=None)
        if len(self) == 0:
            # for multi-company
            # company_id = self.env.user.company_id
            company_id = self.env.company
        else:
            company_id = self[0].company_id
        if not currency:
            currency = company_id.currency_id
        taxes = []
        prec = currency.decimal_places

        round_tax = False if company_id.tax_calculation_rounding_method == 'round_globally' else True
        round_total = True
        if 'round' in self.env.context:
            round_tax = bool(self.env.context['round'])
            round_total = bool(self.env.context['round'])

        if not round_tax:
            prec += 5

        base_values = self.env.context.get('base_values')
        if not base_values:
            total_excluded = total_included = base = round(price_unit * quantity, prec)
        else:
            total_excluded, total_included, base = base_values

        for tax in self.sorted(key=lambda r: r.sequence):
            if tax.amount_type == 'group':
                children = tax.children_tax_ids.with_context(base_values=(total_excluded, total_included, base))
                ret = children.compute_all(price_unit, currency, quantity, product, partner)
                total_excluded = ret['total_excluded']
                base = ret['base'] if tax.include_base_amount else base
                total_included = ret['total_included']
                tax_amount = total_included - total_excluded
                taxes += ret['taxes']
                continue

            if invoice:
                tax_amount = tax._compute_amount_total(base, price_unit, quantity, product, partner)
            else:
                tax_amount = tax._compute_amount(base, price_unit, quantity, product, partner)

            if not round_tax:
                tax_amount = round(tax_amount, prec)
            else:
                tax_amount = currency.round(tax_amount)

            if tax.price_include:
                total_excluded -= tax_amount
                #base -= tax_amount
            else:
                total_included += tax_amount

            # Keep base amount used for the current tax
            tax_base = base

            if tax.include_base_amount:
                base += tax_amount

            taxes.append({
                'id': tax.id,
                'name': tax.with_context(**{'lang': partner.lang} if partner else {}).name,
                'amount': tax_amount,
                'base': tax_base,
                'sequence': tax.sequence,
                'account_id': tax.account_id.id,
                'refund_account_id': tax.refund_account_id.id,
                'analytic': tax.analytic,
                'tax_id': tax.id,
                'price_include': tax.price_include,
            })

        return {
            'taxes': sorted(taxes, key=lambda k: k['sequence']),
            'total_excluded': currency.round(total_excluded) if round_total else total_excluded,
            'total_included': currency.round(total_included) if round_total else total_included,
            'base': base,
        }






    # # def compute_all(self, price_unit, currency=None, quantity=1.0, product=None, partner=None, is_refund=False, handle_price_include=True):

    # #     if not self:
    # #         company = self.env.company
    # #     else:
    # #         company = self[0].company_id

    # #     # 1) Flatten the taxes.
    # #     taxes = self.flatten_taxes_hierarchy()


    # #     base_excluded_flag = False  # price_include=False && include_base_amount=True
    # #     included_flag = False  # price_include=True
    # #     for tax in taxes:
    # #         if tax.price_include:
    # #             included_flag = True
    # #         elif tax.include_base_amount:
    # #             base_excluded_flag = True
    # #         if base_excluded_flag and included_flag:
    # #             raise UserError(_('Unable to mix any taxes being price included with taxes affecting the base amount but not included in price.'))


    # #     if not currency:
    # #         currency = company.currency_id

    # #     prec = currency.decimal_places

    # #     round_tax = False if company.tax_calculation_rounding_method == 'round_globally' else True
    # #     round_total = True
    # #     if 'round' in self.env.context:
    # #         round_tax = bool(self.env.context['round'])
    # #         round_total = bool(self.env.context['round'])

    # #     # if not round_tax:
    # #     prec += 5


    # #     def recompute_base(base_amount, fixed_amount, percent_amount, division_amount):
    # #         return (base_amount - fixed_amount) / (1.0 + percent_amount / 100.0) * (100 - division_amount) / 100

    # #     base = round(price_unit * quantity, prec)


    # #     sign = 1
    # #     if base < 0:
    # #         base = -base
    # #         sign = -1

    # #     # Store the totals to reach when using price_include taxes (only the last price included in row)
    # #     total_included_checkpoints = {}
    # #     i = len(taxes) - 1
    # #     store_included_tax_total = True
    # #     # Keep track of the accumulated included fixed/percent amount.
    # #     incl_fixed_amount = incl_percent_amount = incl_division_amount = 0
    # #     # Store the tax amounts we compute while searching for the total_excluded
    # #     cached_tax_amounts = {}
    # #     if handle_price_include:
    # #         for tax in reversed(taxes):
    # #             tax_repartition_lines = (
    # #                 is_refund
    # #                 and tax.refund_repartition_line_ids
    # #                 or tax.invoice_repartition_line_ids
    # #             ).filtered(lambda x: x.repartition_type == "tax")
    # #             sum_repartition_factor = sum(tax_repartition_lines.mapped("factor"))

    # #             if tax.include_base_amount:
    # #                 base = recompute_base(base, incl_fixed_amount, incl_percent_amount, incl_division_amount)
    # #                 incl_fixed_amount = incl_percent_amount = incl_division_amount = 0
    # #                 store_included_tax_total = True
    # #             if tax.price_include or self._context.get('force_price_include'):
    # #                 if tax.amount_type == 'percent':
    # #                     incl_percent_amount += tax.amount * sum_repartition_factor
    # #                 elif tax.amount_type == 'division':
    # #                     incl_division_amount += tax.amount * sum_repartition_factor
    # #                 elif tax.amount_type == 'fixed':
    # #                     incl_fixed_amount += quantity * tax.amount * sum_repartition_factor
    # #                 else:
    # #                     # tax.amount_type == other (python)
    # #                     tax_amount = tax._compute_amount(base, price_unit, quantity, product, partner) * sum_repartition_factor
    # #                     incl_fixed_amount += tax_amount
    # #                     # Avoid unecessary re-computation
    # #                     cached_tax_amounts[i] = tax_amount
    # #                 if store_included_tax_total:
    # #                     total_included_checkpoints[i] = base
    # #                     store_included_tax_total = False
    # #             i -= 1

    # #     total_excluded = recompute_base(base, incl_fixed_amount, incl_percent_amount, incl_division_amount)


    # #     base = total_included = total_void = total_excluded

    # #     taxes_vals = []
    # #     i = 0
    # #     cumulated_tax_included_amount = 0
    # #     for tax in taxes:
    # #         tax_repartition_lines = (is_refund and tax.refund_repartition_line_ids or tax.invoice_repartition_line_ids).filtered(lambda x: x.repartition_type == 'tax')
    # #         sum_repartition_factor = sum(tax_repartition_lines.mapped('factor'))

    # #         #compute the tax_amount
    # #         if (self._context.get('force_price_include') or tax.price_include) and total_included_checkpoints.get(i):
    # #             # We know the total to reach for that tax, so we make a substraction to avoid any rounding issues
    # #             tax_amount = total_included_checkpoints[i] - (base + cumulated_tax_included_amount)
    # #             cumulated_tax_included_amount = 0
    # #         else:
    # #             tax_amount = tax.with_context(force_price_include=False)._compute_amount(
    # #                 base, sign * price_unit, quantity, product, partner)

    # #         # Round the tax_amount multiplied by the computed repartition lines factor.
    # #         tax_amount = round(tax_amount, prec)
    # #         factorized_tax_amount = round(tax_amount * sum_repartition_factor, prec)

    # #         if tax.price_include and not total_included_checkpoints.get(i):
    # #             cumulated_tax_included_amount += factorized_tax_amount

    # #         subsequent_taxes = self.env['account.tax']
    # #         subsequent_tags = self.env['account.account.tag']
    # #         if tax.include_base_amount:
    # #             subsequent_taxes = taxes[i+1:]
    # #             subsequent_tags = subsequent_taxes.get_tax_tags(is_refund, 'base')

    # #         repartition_line_amounts = [round(tax_amount * line.factor, prec) for line in tax_repartition_lines]
    # #         total_rounding_error = round(factorized_tax_amount - sum(repartition_line_amounts), prec)
    # #         nber_rounding_steps = int(abs(total_rounding_error / currency.rounding))
    # #         rounding_error = round(nber_rounding_steps and total_rounding_error / nber_rounding_steps or 0.0, prec)

    # #         for repartition_line, line_amount in zip(tax_repartition_lines, repartition_line_amounts):

    # #             if nber_rounding_steps:
    # #                 line_amount += rounding_error
    # #                 nber_rounding_steps -= 1

    # #             taxes_vals.append({
    # #                 'id': tax.id,
    # #                 'name': partner and tax.with_context(lang=partner.lang).name or tax.name,
    # #                 'amount': sign * line_amount,
    # #                 'base': round(sign * base, prec),
    # #                 'sequence': tax.sequence,
    # #                 'account_id': tax.cash_basis_transition_account_id.id if tax.tax_exigibility == 'on_payment' else repartition_line.account_id.id,
    # #                 'analytic': tax.analytic,
    # #                 'price_include': tax.price_include or self._context.get('force_price_include'),
    # #                 'tax_exigibility': tax.tax_exigibility,
    # #                 'tax_repartition_line_id': repartition_line.id,
    # #                 'tag_ids': (repartition_line.tag_ids + subsequent_tags).ids,
    # #                 'tax_ids': subsequent_taxes.ids,
    # #             })

    # #             if not repartition_line.account_id:
    # #                 total_void += line_amount

    # #         # Affect subsequent taxes
    # #         if tax.include_base_amount:
    # #             base += factorized_tax_amount

    # #         total_included += factorized_tax_amount
    # #         i += 1

    # #     return {
    # #         'base_tags': taxes.mapped(is_refund and 'refund_repartition_line_ids' or 'invoice_repartition_line_ids').filtered(lambda x: x.repartition_type == 'base').mapped('tag_ids').ids,
    # #         'taxes': taxes_vals,
    # #         'total_excluded': sign * (currency.round(total_excluded) if round_total else total_excluded),
    # #         'total_included': sign * (currency.round(total_included) if round_total else total_included),
    # #         'total_void': sign * (currency.round(total_void) if round_total else total_void),
    # #     }











    def compute_amortized_tax(self, price_unit, currency=None, quantity=1.0, partner=None,payment = None,invoice = None):
        if len(self) == 0:
            company_id = self.env.company
        else:
            company_id = self[0].company_id
        if not currency:
            currency = company_id.currency_id
        taxes = []
        prec = currency.decimal_places

        round_tax = False if company_id.tax_calculation_rounding_method == 'round_globally' else True
        if 'round' in self.env.context:
            round_tax = bool(self.env.context['round'])

        if not round_tax:
            prec += 5

        base_values = self.env.context.get('base_values')
        if not base_values:
            total_excluded = total_included = base = round(price_unit * quantity, prec)
        else:
            total_excluded, total_included, base = base_values

        for tax in self.sorted(key=lambda r: r.sequence):
            if tax.amount_type == 'group':
                children = tax.children_tax_ids.with_context(base_values=(total_excluded, total_included, base))
                ret = children.compute_amortized_tax(price_unit, currency, quantity, partner)
                total_excluded = ret['total_excluded']
                base = ret['base'] if tax.include_base_amount else base
                total_included = ret['total_included']
                tax_amount = total_included - total_excluded
                taxes += ret['taxes']
                continue

            #if invoice:
                #tax_amount = tax._compute_amount_total(base, price_unit, quantity,  partner)
            #else:
            tax_amount = tax._compute_amount_total(base, price_unit, quantity, partner)

            if not round_tax:
                tax_amount = round(tax_amount, prec)
            else:
                tax_amount = currency.round(tax_amount)

            #if tax.price_include:
                #total_excluded -= tax_amount
                #base -= tax_amount
            #else:
            total_included += tax_amount

            # Keep base amount used for the current tax
            tax_base = base

            if tax.include_base_amount:
                base += tax_amount

            account_id = tax.mapped('invoice_repartition_line_ids.account_id')

            taxes.append({
                #'id': tax.id,
                'name': tax.with_context(**{'lang': partner.lang} if partner else {}).name,
                'amount':- tax_amount,
                'base':- tax_base,
                'ref': invoice.invoice_name,
                'base_ref': invoice.ref,
                'date': invoice.invoice_date,
                'partner_id': partner.id,
                'payment_id': payment.id,
                'account_id': account_id and account_id.id,
                'tax_group': tax.tax_group,
                'tax_id': tax.id,
                'type_tax_use': tax.type_tax_use,
            })

        return {
            'taxes': sorted(taxes),
        }


