# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
import uuid

from itertools import groupby
from datetime import datetime, timedelta
from werkzeug.urls import url_encode

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.models import expression
from odoo.tools import float_is_zero, float_compare, formatLang, date_utils, DEFAULT_SERVER_DATETIME_FORMAT
from odoo.addons import decimal_precision as dp
from pprint import pprint as pp


class AccountMove(models.Model):
    _inherit = 'account.move'

    # discount_percent = fields.Float(string='Discount (%)',  digits='Discount', default=0.0)
    # discount_amount = fields.Float(string='Discount Amount',
    #                                      readonly=True,digits='Discount', store=True, tracking= 5)
    # discount_fix = fields.Float(string='Discount Fix',  digits='Discount', default=0.0)
    # discount_total = fields.Float(string='Discount Total',
    #                                      readonly=True,digits='Discount', store=True, tracking=5)
    # after_discount = fields.Float(string='Subtotal', digits='Discount', default=0.0)


    discount_percent = fields.Float(string='Discount (%)',  digits='Discount', default=0.0)
    discount_amount = fields.Float(string='Discount Amount',
                                         readonly=True,
                                         compute='_compute_amount',digits='Discount', store=True, tracking= 5)
    discount_fix = fields.Float(string='Discount Fix',  digits='Discount', default=0.0)
    discount_total = fields.Float(string='Discount Total',
                                         readonly=False,digits='Discount',
                                         compute='_compute_amount', store=True, tracking=5)
    after_discount = fields.Float(string='Subtotal', digits='Discount', default=0.0, compute='_compute_amount')


    @api.depends(
        'line_ids.matched_debit_ids.debit_move_id.move_id.payment_id.is_matched',
        'line_ids.matched_debit_ids.debit_move_id.move_id.line_ids.amount_residual',
        'line_ids.matched_debit_ids.debit_move_id.move_id.line_ids.amount_residual_currency',
        'line_ids.matched_credit_ids.credit_move_id.move_id.payment_id.is_matched',
        'line_ids.matched_credit_ids.credit_move_id.move_id.line_ids.amount_residual',
        'line_ids.matched_credit_ids.credit_move_id.move_id.line_ids.amount_residual_currency',
        'line_ids.debit',
        'line_ids.credit',
        'line_ids.currency_id',
        'line_ids.amount_currency',
        'line_ids.amount_residual',
        'line_ids.amount_residual_currency',
        'line_ids.payment_id.state',
        'discount_percent','discount_fix','discount_total',
        'line_ids.full_reconcile_id')
    def _compute_amount(self):

        res = super()._compute_amount()
        
        for move in self:
            base = sum([l.after_line_discount for l in move.invoice_line_ids])
            amount_untaxed = amount_tax  =  discount_total = after_discount =  discount_amount = subtotal = 0.0

  

            discount_amount = base * (move.discount_percent / 100)
            # discount_amount = move.amount_untaxed * (move.discount_percent / 100)
            discount_total = discount_amount + move.discount_fix
            # after_discount = amount_untaxed - discount_total


            move.update({
                'discount_amount': discount_amount ,
                'discount_total': discount_total ,
                'after_discount': base ,
                # 'amount_untaxed': after_discount ,
                # 'amount_tax': amount_tax,
                # 'amount_total': amount_untaxed - discount_total + amount_tax,

            })

            # # for line in move.invoice_line_ids:
            # #     price = line.price_unit - (line.price_unit * (line.discount / 100))
            # #     price -= (line.discount_fix / (line.quantity if line.quantity != 0 else 1))


            # #     base += price * line.quantity

                

            # # # # #     factor = (line.price_subtotal / move.amount_untaxed) if move.amount_untaxed else 0
            # # # # #     # global_discount_amount = discount_amount * factor
            # # # # #     # global_discount_fix = discount_fix * factor
            # # # # #     # global_discount_total = global_discount_amount + global_discount_fix

           
            # #     line.update({

            # #         # 'global_discount_total': move.discount_total *  factor,
            # #         'after_line_discount': base,
            # #     })



        return res
    




    def update_BF_discount(self):
        for move in self:
            base = sum(o.after_line_discount for o in move.invoice_line_ids)
            discount_amount = base * (move.discount_percent / 100)
            discount_fix = move.discount_fix * ((base / move.amount_untaxed) if move.amount_untaxed else 0)
            for line in move.invoice_line_ids:
                factor = (line.after_line_discount / base) if base else 0
                global_discount_amount = discount_amount * factor
                global_discount_fix = discount_fix * factor
                global_discount_total = global_discount_amount + global_discount_fix
                after_global_discount = line.after_line_discount - global_discount_total
                line.update({
                    'global_discount_amount': global_discount_amount ,
                    'global_discount_fix': global_discount_fix ,
                    'global_discount_total': global_discount_total ,
                    'after_global_discount': after_global_discount,
                })





    # # @api.onchange('discount_percent', 'discount_fix', 'discount_total')
    # # def _onchange_discount(self):
    # #     for move in self:
    # #         base = move.amount_untaxed
    # #         discount_amount = base * (move.discount_percent / 100)
    # #         discount_fix = move.discount_fix * ((base / move.amount_untaxed) if move.amount_untaxed else 0)
    # #         for line in move.invoice_line_ids:
    # #             # # # factor = (line.price_subtotal / base) if base else 0
    # #             # # # global_discount_amount = discount_amount * factor
    # #             # # # global_discount_fix = discount_fix * factor
    # #             # # # global_discount_total = global_discount_amount + global_discount_fix
    # #             # # # # after_global_discount = line.after_line_discount - global_discount_total
    # #             # # # line.update({
    # #             # # #     # 'global_discount_amount': global_discount_amount ,
    # #             # # #     # 'global_discount_fix': global_discount_fix ,
    # #             # # #     'global_discount_total': global_discount_total ,
    # #             # # #     # 'after_global_discount': after_global_discount,
    # #             # # # })

    # #             line._onchange_price_subtotal()
    # #         move._recompute_tax_lines(recompute_tax_base_amount = True)


    def _recompute_tax_lines(self, recompute_tax_base_amount=False, tax_rep_lines_to_recompute=None):
        """ Compute the dynamic tax lines of the journal entry.

        :param recompute_tax_base_amount: Flag forcing only the recomputation of the `tax_base_amount` field.
        """
        self.ensure_one()
        in_draft_mode = self != self._origin

        def _serialize_tax_grouping_key(grouping_dict):
            ''' Serialize the dictionary values to be used in the taxes_map.
            :param grouping_dict: The values returned by '_get_tax_grouping_key_from_tax_line' or '_get_tax_grouping_key_from_base_line'.
            :return: A string representing the values.
            '''
            return '-'.join(str(v) for v in grouping_dict.values())

        def _compute_base_line_taxes(base_line):
            ''' Compute taxes amounts both in company currency / foreign currency as the ratio between
            amount_currency & balance could not be the same as the expected currency rate.
            The 'amount_currency' value will be set on compute_all(...)['taxes'] in multi-currency.
            :param base_line:   The account.move.line owning the taxes.
            :return:            The result of the compute_all method.
            '''
            move = base_line.move_id

            # 2565
            discount = base_line.discount
            quantity = base_line.quantity

            price_unit= base_line.price_unit
            base = price_unit * quantity
 
            global_discount_total =  (move.discount_percent/100) * base  
            discount_amount = (((discount/100) * base )   +   base_line.discount_fix  +  global_discount_total)
            discount = (discount_amount/ (base or 1 )) * 100





            price_unit = base_line.price_unit * (1 - (discount / 100.0))
            # price_unit -= (base_line.discount_fix / (quantity if quantity != 0 else 1))
            # price_unit -= (base_line.global_discount_total / (quantity if quantity != 0 else 1))




            if move.is_invoice(include_receipts=True):
                handle_price_include = True
                sign = -1 if move.is_inbound() else 1
                quantity = base_line.quantity
                is_refund = move.move_type in ('out_refund', 'in_refund')
                # price_unit_wo_discount = sign * base_line.price_unit * (1 - (base_line.discount / 100.0))

                price_unit_wo_discount = sign * price_unit
            else:
                handle_price_include = False
                quantity = 1.0
                tax_type = base_line.tax_ids[0].type_tax_use if base_line.tax_ids else None
                is_refund = (tax_type == 'sale' and base_line.debit) or (tax_type == 'purchase' and base_line.credit)
                price_unit_wo_discount = base_line.amount_currency

            return base_line.tax_ids._origin.with_context(force_sign=move._get_tax_force_sign()).compute_all(
                price_unit_wo_discount,
                currency=base_line.currency_id,
                quantity=quantity,
                product=base_line.product_id,
                partner=base_line.partner_id,
                is_refund=is_refund,
                handle_price_include=handle_price_include,
                include_caba_tags=move.always_tax_exigible,
            )

        taxes_map = {}

        # ==== Add tax lines ====
        to_remove = self.env['account.move.line']
        for line in self.line_ids.filtered('tax_repartition_line_id'):
            grouping_dict = self._get_tax_grouping_key_from_tax_line(line)
            grouping_key = _serialize_tax_grouping_key(grouping_dict)
            if grouping_key in taxes_map:
                # A line with the same key does already exist, we only need one
                # to modify it; we have to drop this one.
                to_remove += line
            else:
                taxes_map[grouping_key] = {
                    'tax_line': line,
                    'amount': 0.0,
                    'tax_base_amount': 0.0,
                    'grouping_dict': False,
                }
        if not recompute_tax_base_amount:
            self.line_ids -= to_remove

        # ==== Mount base lines ====
        for line in self.line_ids.filtered(lambda line: not line.tax_repartition_line_id):
            # Don't call compute_all if there is no tax.
            if not line.tax_ids:
                if not recompute_tax_base_amount:
                    line.tax_tag_ids = [(5, 0, 0)]
                continue

            compute_all_vals = _compute_base_line_taxes(line)

            # Assign tags on base line
            if not recompute_tax_base_amount:
                line.tax_tag_ids = compute_all_vals['base_tags'] or [(5, 0, 0)]

            for tax_vals in compute_all_vals['taxes']:
                grouping_dict = self._get_tax_grouping_key_from_base_line(line, tax_vals)
                grouping_key = _serialize_tax_grouping_key(grouping_dict)

                tax_repartition_line = self.env['account.tax.repartition.line'].browse(tax_vals['tax_repartition_line_id'])
                tax = tax_repartition_line.invoice_tax_id or tax_repartition_line.refund_tax_id

                taxes_map_entry = taxes_map.setdefault(grouping_key, {
                    'tax_line': None,
                    'amount': 0.0,
                    'tax_base_amount': 0.0,
                    'grouping_dict': False,
                })
                taxes_map_entry['amount'] += tax_vals['amount']
                taxes_map_entry['tax_base_amount'] += self._get_base_amount_to_display(tax_vals['base'], tax_repartition_line, tax_vals['group'])
                taxes_map_entry['grouping_dict'] = grouping_dict

        # ==== Pre-process taxes_map ====
        taxes_map = self._preprocess_taxes_map(taxes_map)

        # ==== Process taxes_map ====
        for taxes_map_entry in taxes_map.values():
            # The tax line is no longer used in any base lines, drop it.
            if taxes_map_entry['tax_line'] and not taxes_map_entry['grouping_dict']:
                if not recompute_tax_base_amount:
                    self.line_ids -= taxes_map_entry['tax_line']
                continue

            currency = self.env['res.currency'].browse(taxes_map_entry['grouping_dict']['currency_id'])

            # Don't create tax lines with zero balance.
            if currency.is_zero(taxes_map_entry['amount']):
                if taxes_map_entry['tax_line'] and not recompute_tax_base_amount:
                    self.line_ids -= taxes_map_entry['tax_line']
                continue

            # tax_base_amount field is expressed using the company currency.
            tax_base_amount = currency._convert(taxes_map_entry['tax_base_amount'], self.company_currency_id, self.company_id, self.date or fields.Date.context_today(self))

            # Recompute only the tax_base_amount.
            if recompute_tax_base_amount:
                if taxes_map_entry['tax_line']:
                    taxes_map_entry['tax_line'].tax_base_amount = tax_base_amount
                continue

            balance = currency._convert(
                taxes_map_entry['amount'],
                self.company_currency_id,
                self.company_id,
                self.date or fields.Date.context_today(self),
            )
            to_write_on_line = {
                'amount_currency': taxes_map_entry['amount'],
                'currency_id': taxes_map_entry['grouping_dict']['currency_id'],
                'debit': balance > 0.0 and balance or 0.0,
                'credit': balance < 0.0 and -balance or 0.0,
                'tax_base_amount': tax_base_amount,
            }

            if taxes_map_entry['tax_line']:
                # Update an existing tax line.
                if tax_rep_lines_to_recompute and taxes_map_entry['tax_line'].tax_repartition_line_id not in tax_rep_lines_to_recompute:
                    continue

                taxes_map_entry['tax_line'].update(to_write_on_line)
            else:
                # Create a new tax line.
                create_method = in_draft_mode and self.env['account.move.line'].new or self.env['account.move.line'].create
                tax_repartition_line_id = taxes_map_entry['grouping_dict']['tax_repartition_line_id']
                tax_repartition_line = self.env['account.tax.repartition.line'].browse(tax_repartition_line_id)

                if tax_rep_lines_to_recompute and tax_repartition_line not in tax_rep_lines_to_recompute:
                    continue

                tax = tax_repartition_line.invoice_tax_id or tax_repartition_line.refund_tax_id
                taxes_map_entry['tax_line'] = create_method({
                    **to_write_on_line,
                    'name': tax.name,
                    'move_id': self.id,
                    'company_id': self.company_id.id,
                    'company_currency_id': self.company_currency_id.id,
                    'tax_base_amount': tax_base_amount,
                    'exclude_from_invoice_tab': True,
                    **taxes_map_entry['grouping_dict'],
                })

            if in_draft_mode:
                taxes_map_entry['tax_line'].update(taxes_map_entry['tax_line']._get_fields_onchange_balance(force_computation=True))


    def _recompute_tax_lines(self, recompute_tax_base_amount=False, tax_rep_lines_to_recompute=None):
        """ Compute the dynamic tax lines of the journal entry.

        :param recompute_tax_base_amount: Flag forcing only the recomputation of the `tax_base_amount` field.
        """
        self.ensure_one()
        in_draft_mode = self != self._origin

        def _serialize_tax_grouping_key(grouping_dict):
            ''' Serialize the dictionary values to be used in the taxes_map.
            :param grouping_dict: The values returned by '_get_tax_grouping_key_from_tax_line' or '_get_tax_grouping_key_from_base_line'.
            :return: A string representing the values.
            '''
            return '-'.join(str(v) for v in grouping_dict.values())

        def _compute_base_line_taxes(base_line):
            ''' Compute taxes amounts both in company currency / foreign currency as the ratio between
            amount_currency & balance could not be the same as the expected currency rate.
            The 'amount_currency' value will be set on compute_all(...)['taxes'] in multi-currency.
            :param base_line:   The account.move.line owning the taxes.
            :return:            The result of the compute_all method.
            '''
            move = base_line.move_id

            if move.is_invoice(include_receipts=True):
                handle_price_include = True
                sign = -1 if move.is_inbound() else 1
                quantity = base_line.quantity


                # 2565
                discount = base_line.discount

                price_unit = base_line.price_unit * (1 - (discount / 100.0))
                price_unit -= (base_line.discount_fix / (quantity if quantity != 0 else 1))
                price_unit -= (base_line.global_discount_total / (quantity if quantity != 0 else 1))



                price_unit_wo_discount = sign * price_unit





                is_refund = move.move_type in ('out_refund', 'in_refund')
                # price_unit_wo_discount = sign * base_line.price_unit * (1 - (base_line.discount / 100.0))
            else:
                handle_price_include = False
                quantity = 1.0
                tax_type = base_line.tax_ids[0].type_tax_use if base_line.tax_ids else None
                is_refund = (tax_type == 'sale' and base_line.debit) or (tax_type == 'purchase' and base_line.credit)
                price_unit_wo_discount = base_line.amount_currency

            return base_line.tax_ids._origin.with_context(force_sign=move._get_tax_force_sign()).compute_all(
                price_unit_wo_discount,
                currency=base_line.currency_id,
                quantity=quantity,
                product=base_line.product_id,
                partner=base_line.partner_id,
                is_refund=is_refund,
                handle_price_include=handle_price_include,
                include_caba_tags=move.always_tax_exigible,
            )

        taxes_map = {}

        # ==== Add tax lines ====
        to_remove = self.env['account.move.line']
        for line in self.line_ids.filtered('tax_repartition_line_id'):
            grouping_dict = self._get_tax_grouping_key_from_tax_line(line)
            grouping_key = _serialize_tax_grouping_key(grouping_dict)
            if grouping_key in taxes_map:
                # A line with the same key does already exist, we only need one
                # to modify it; we have to drop this one.
                to_remove += line
            else:
                taxes_map[grouping_key] = {
                    'tax_line': line,
                    'amount': 0.0,
                    'tax_base_amount': 0.0,
                    'grouping_dict': False,
                }
        if not recompute_tax_base_amount:
            self.line_ids -= to_remove

        # ==== Mount base lines ====
        for line in self.line_ids.filtered(lambda line: not line.tax_repartition_line_id):
            # Don't call compute_all if there is no tax.
            if not line.tax_ids:
                if not recompute_tax_base_amount:
                    line.tax_tag_ids = [(5, 0, 0)]
                continue

            compute_all_vals = _compute_base_line_taxes(line)

            # Assign tags on base line
            if not recompute_tax_base_amount:
                line.tax_tag_ids = compute_all_vals['base_tags'] or [(5, 0, 0)]

            for tax_vals in compute_all_vals['taxes']:
                grouping_dict = self._get_tax_grouping_key_from_base_line(line, tax_vals)
                grouping_key = _serialize_tax_grouping_key(grouping_dict)

                tax_repartition_line = self.env['account.tax.repartition.line'].browse(tax_vals['tax_repartition_line_id'])
                tax = tax_repartition_line.invoice_tax_id or tax_repartition_line.refund_tax_id

                taxes_map_entry = taxes_map.setdefault(grouping_key, {
                    'tax_line': None,
                    'amount': 0.0,
                    'tax_base_amount': 0.0,
                    'grouping_dict': False,
                })
                taxes_map_entry['amount'] += tax_vals['amount']
                taxes_map_entry['tax_base_amount'] += self._get_base_amount_to_display(tax_vals['base'], tax_repartition_line, tax_vals['group'])
                taxes_map_entry['grouping_dict'] = grouping_dict

        # ==== Pre-process taxes_map ====
        taxes_map = self._preprocess_taxes_map(taxes_map)

        # ==== Process taxes_map ====
        for taxes_map_entry in taxes_map.values():
            # The tax line is no longer used in any base lines, drop it.
            if taxes_map_entry['tax_line'] and not taxes_map_entry['grouping_dict']:
                if not recompute_tax_base_amount:
                    self.line_ids -= taxes_map_entry['tax_line']
                continue

            currency = self.env['res.currency'].browse(taxes_map_entry['grouping_dict']['currency_id'])

            # Don't create tax lines with zero balance.
            if currency.is_zero(taxes_map_entry['amount']):
                if taxes_map_entry['tax_line'] and not recompute_tax_base_amount:
                    self.line_ids -= taxes_map_entry['tax_line']
                continue

            # tax_base_amount field is expressed using the company currency.
            tax_base_amount = currency._convert(taxes_map_entry['tax_base_amount'], self.company_currency_id, self.company_id, self.date or fields.Date.context_today(self))

            # Recompute only the tax_base_amount.
            if recompute_tax_base_amount:
                if taxes_map_entry['tax_line']:
                    taxes_map_entry['tax_line'].tax_base_amount = tax_base_amount
                continue

            balance = currency._convert(
                taxes_map_entry['amount'],
                self.company_currency_id,
                self.company_id,
                self.date or fields.Date.context_today(self),
            )
            to_write_on_line = {
                'amount_currency': taxes_map_entry['amount'],
                'currency_id': taxes_map_entry['grouping_dict']['currency_id'],
                'debit': balance > 0.0 and balance or 0.0,
                'credit': balance < 0.0 and -balance or 0.0,
                'tax_base_amount': tax_base_amount,
            }

            if taxes_map_entry['tax_line']:
                # Update an existing tax line.
                if tax_rep_lines_to_recompute and taxes_map_entry['tax_line'].tax_repartition_line_id not in tax_rep_lines_to_recompute:
                    continue

                taxes_map_entry['tax_line'].update(to_write_on_line)
            else:
                # Create a new tax line.
                create_method = in_draft_mode and self.env['account.move.line'].new or self.env['account.move.line'].create
                tax_repartition_line_id = taxes_map_entry['grouping_dict']['tax_repartition_line_id']
                tax_repartition_line = self.env['account.tax.repartition.line'].browse(tax_repartition_line_id)

                if tax_rep_lines_to_recompute and tax_repartition_line not in tax_rep_lines_to_recompute:
                    continue

                tax = tax_repartition_line.invoice_tax_id or tax_repartition_line.refund_tax_id
                taxes_map_entry['tax_line'] = create_method({
                    **to_write_on_line,
                    'name': tax.name,
                    'move_id': self.id,
                    'company_id': self.company_id.id,
                    'company_currency_id': self.company_currency_id.id,
                    'tax_base_amount': tax_base_amount,
                    'exclude_from_invoice_tab': True,
                    **taxes_map_entry['grouping_dict'],
                })

            if in_draft_mode:
                taxes_map_entry['tax_line'].update(taxes_map_entry['tax_line']._get_fields_onchange_balance(force_computation=True))












    def _recompute_tax_linesXXXX(self, recompute_tax_base_amount=False):
        """ Compute the dynamic tax lines of the journal entry.

        :param recompute_tax_base_amount: Flag forcing only the recomputation of the `tax_base_amount` field.
        """
        self.ensure_one()
        in_draft_mode = self != self._origin

        def _serialize_tax_grouping_key(grouping_dict):
            ''' Serialize the dictionary values to be used in the taxes_map.
            :param grouping_dict: The values returned by '_get_tax_grouping_key_from_tax_line' or '_get_tax_grouping_key_from_base_line'.
            :return: A string representing the values.
            '''
            return '-'.join(str(v) for v in grouping_dict.values())

        def _compute_base_line_taxes(base_line):
            ''' Compute taxes amounts both in company currency / foreign currency as the ratio between
            amount_currency & balance could not be the same as the expected currency rate.
            The 'amount_currency' value will be set on compute_all(...)['taxes'] in multi-currency.
            :param base_line:   The account.move.line owning the taxes.
            :return:            The result of the compute_all method.
            '''
            move = base_line.move_id

            if move.is_invoice(include_receipts=True):
                handle_price_include = True
                sign = -1 if move.is_inbound() else 1
                quantity = base_line.quantity


                # 2565
                discount = base_line.discount

                price_unit = base_line.price_unit * (1 - (discount / 100.0))
                price_unit -= (base_line.discount_fix / (quantity if quantity != 0 else 1))
                price_unit -= (base_line.global_discount_total / (quantity if quantity != 0 else 1))



                price_unit_wo_discount = sign * price_unit


                # # # # price_unit_wo_discount = sign * base_line.price_unit * (1 - (base_line.discount / 100.0))
                tax_type = 'sale' if move.move_type.startswith('out_') else 'purchase'
                is_refund = move.move_type in ('out_refund', 'in_refund')
            else:
                handle_price_include = False
                quantity = 1.0
                price_unit_wo_discount = base_line.amount_currency if base_line.currency_id else base_line.balance
                tax_type = base_line.tax_ids[0].type_tax_use if base_line.tax_ids else None
                is_refund = (tax_type == 'sale' and base_line.debit) or (tax_type == 'purchase' and base_line.credit)

            balance_taxes_res = base_line.tax_ids._origin.with_context(force_sign=move._get_tax_force_sign()).compute_all(
                price_unit_wo_discount,
                currency=base_line.currency_id or base_line.company_currency_id,
                # quantity=1,
                quantity=quantity,
                product=base_line.product_id,
                partner=base_line.partner_id,
                is_refund=is_refund,
                handle_price_include=handle_price_include,
            )

            if move.move_type == 'entry':
                repartition_field = is_refund and 'refund_repartition_line_ids' or 'invoice_repartition_line_ids'
                repartition_tags = base_line.tax_ids.flatten_taxes_hierarchy().mapped(repartition_field).filtered(lambda x: x.repartition_type == 'base').tag_ids
                tags_need_inversion = self._tax_tags_need_inversion(move, is_refund, tax_type)
                if tags_need_inversion:
                    balance_taxes_res['base_tags'] = base_line._revert_signed_tags(repartition_tags).ids
                    for tax_res in balance_taxes_res['taxes']:
                        tax_res['tag_ids'] = base_line._revert_signed_tags(self.env['account.account.tag'].browse(tax_res['tag_ids'])).ids

            return balance_taxes_res

        taxes_map = {}

        # ==== Add tax lines ====
        to_remove = self.env['account.move.line']
        for line in self.line_ids.filtered('tax_repartition_line_id'):
            grouping_dict = self._get_tax_grouping_key_from_tax_line(line)
            grouping_key = _serialize_tax_grouping_key(grouping_dict)
            if grouping_key in taxes_map:
                # A line with the same key does already exist, we only need one
                # to modify it; we have to drop this one.
                to_remove += line
            else:
                taxes_map[grouping_key] = {
                    'tax_line': line,
                    'amount': 0.0,
                    'tax_base_amount': 0.0,
                    'grouping_dict': False,
                }
        if not recompute_tax_base_amount:
            self.line_ids -= to_remove

        # ==== Mount base lines ====
        for line in self.line_ids.filtered(lambda line: not line.tax_repartition_line_id):
            # Don't call compute_all if there is no tax.
            if not line.tax_ids:
                if not recompute_tax_base_amount:
                    line.tag_ids = [(5, 0, 0)]
                continue

            compute_all_vals = _compute_base_line_taxes(line)

            # Assign tags on base line
            if not recompute_tax_base_amount:
                line.tag_ids = compute_all_vals['base_tags'] or [(5, 0, 0)]

            tax_exigible = True
            for tax_vals in compute_all_vals['taxes']:
                grouping_dict = self._get_tax_grouping_key_from_base_line(line, tax_vals)
                grouping_key = _serialize_tax_grouping_key(grouping_dict)

                tax_repartition_line = self.env['account.tax.repartition.line'].browse(tax_vals['tax_repartition_line_id'])
                tax = tax_repartition_line.invoice_tax_id or tax_repartition_line.refund_tax_id

                if tax.tax_exigibility == 'on_payment':
                    tax_exigible = False

                taxes_map_entry = taxes_map.setdefault(grouping_key, {
                    'tax_line': None,
                    'amount': 0.0,
                    'tax_base_amount': 0.0,
                    'grouping_dict': False,
                })
                taxes_map_entry['amount'] += tax_vals['amount']
                taxes_map_entry['tax_base_amount'] += self._get_base_amount_to_display(tax_vals['base'], tax_repartition_line, tax_vals['group'])
                taxes_map_entry['grouping_dict'] = grouping_dict
            if not recompute_tax_base_amount:
                line.tax_exigible = tax_exigible

        # ==== Pre-process taxes_map ====
        taxes_map = self._preprocess_taxes_map(taxes_map)

        # ==== Process taxes_map ====
        for taxes_map_entry in taxes_map.values():
            tax_line = taxes_map_entry['tax_line']

            # The tax line is no longer used in any base lines, drop it.
            if tax_line and not taxes_map_entry['grouping_dict']:
                if not recompute_tax_base_amount:
                    self.line_ids -= tax_line
                continue

            currency_id = taxes_map_entry['grouping_dict']['currency_id']
            currency = self.env['res.currency'].browse(currency_id) if currency_id else False
            conversion_date = self.date or fields.Date.context_today(self)

            # Don't create tax lines with zero balance.
            if (currency or self.company_currency_id).is_zero(taxes_map_entry['amount']):
                if taxes_map_entry['tax_line'] and not recompute_tax_base_amount:
                    self.line_ids -= taxes_map_entry['tax_line']
                continue

            # tax_base_amount field is expressed using the company currency.
            if currency:
                tax_base_amount = currency._convert(taxes_map_entry['tax_base_amount'], self.company_currency_id, self.company_id, conversion_date)

                #kitcle
                if self.currency_rate_invert not in [0,1]:
                    tax_base_amount = currency._convert(taxes_map_entry['tax_base_amount'], self.company_currency_id, self.company_id, conversion_date,self.currency_rate_invert, round=False)

                
            else:
                tax_base_amount = taxes_map_entry['tax_base_amount']

            # Recompute only the tax_base_amount.
            if recompute_tax_base_amount:
                if taxes_map_entry['tax_line']:
                    taxes_map_entry['tax_line'].tax_base_amount = tax_base_amount
                continue

            if currency:
                amount_currency = taxes_map_entry['amount']
                balance = currency._convert(amount_currency, self.company_currency_id, self.company_id, conversion_date)
                #kitcle
                if self.currency_rate_invert not in [0,1]:
                    balance = currency._convert(amount_currency, self.company_currency_id, self.company_id, conversion_date,self.currency_rate_invert, round=False)


            else:
                amount_currency = 0.0
                balance = taxes_map_entry['amount']

            to_write_on_line = {
                'amount_currency': amount_currency,
                'debit': balance > 0.0 and balance or 0.0,
                'credit': balance < 0.0 and -balance or 0.0,
                'tax_base_amount': tax_base_amount,
            }

            if taxes_map_entry['tax_line']:
                # Update an existing tax line.
                taxes_map_entry['tax_line'].update(to_write_on_line)
            else:
                # Create a new tax line.
                create_method = in_draft_mode and self.env['account.move.line'].new or self.env['account.move.line'].create
                tax_repartition_line_id = taxes_map_entry['grouping_dict']['tax_repartition_line_id']
                tax_repartition_line = self.env['account.tax.repartition.line'].browse(tax_repartition_line_id)
                tax = tax_repartition_line.invoice_tax_id or tax_repartition_line.refund_tax_id
                taxes_map_entry['tax_line'] = create_method({
                    **to_write_on_line,
                    'name': tax.name,
                    'move_id': self.id,
                    'company_id': line.company_id.id,
                    'company_currency_id': line.company_currency_id.id,
                    'quantity': 1.0,
                    'date_maturity': False,
                    'exclude_from_invoice_tab': True,
                    'tax_exigible': tax.tax_exigibility == 'on_invoice',
                    **taxes_map_entry['grouping_dict'],


                    'department_id' : self.department_id.id or False,
                    'project_id' : self.project_id.id or False,
                    'branch_id' : self.branch_id.id or False,
                })

            if in_draft_mode:
                taxes_map_entry['tax_line']._onchange_amount_currency()
                taxes_map_entry['tax_line']._onchange_balance()

    # @api.onchange('date', 'currency_id')
    # def _onchange_currency(self):
    #     if not self.currency_id:
    #         return
    #     if self.is_invoice(include_receipts=True):
    #         company_currency = self.company_id.currency_id
    #         has_foreign_currency = self.currency_id and self.currency_id != company_currency

    #         for line in self._get_lines_onchange_currency():
    #             new_currency = has_foreign_currency and self.currency_id
    #             line.currency_id = new_currency
    #             line._onchange_currency()
    #     else:
    #         self.line_ids._onchange_currency()
    #     self._recompute_tax_lines()
    #     self._recompute_dynamic_lines()

    @api.onchange('date', 'currency_id')
    def _onchange_currency(self):
        currency = self.currency_id or self.company_id.currency_id

        if self.is_invoice(include_receipts=True):
            for line in self._get_lines_onchange_currency():
                line.currency_id = currency
                line._onchange_currency()
        else:
            for line in self.line_ids:
                line._onchange_currency()
        self._recompute_tax_lines()
        self._recompute_dynamic_lines(recompute_tax_base_amount=True)
                

class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    # # price_amount = fields.Float(string='Amount',  digits='Product Price', readonly=True, store=True)
    # # discount_amount = fields.Float(string='Discount Amount', digits='Product Price')
    # # discount_fix = fields.Float(string='Discount Amount', digits='Product Price', default=0.0)
    # # discount_total = fields.Float(string='Discount Total', digits='Product Price')
    # # after_line_discount = fields.Float(string='Subtotal', digits='Product Price')

    # discount_perc = fields.Float(string='Dis%', digits='Product Price', default=0.0)
    price_amount = fields.Float(string='Amount', compute='_compute_amount', digits='Product Price', readonly=True, store=True)
    discount_amount = fields.Float(string='Discount Amount', digits='Product Price', compute='_compute_amount')
    discount_fix = fields.Float(string='Discount Amount', digits='Product Price', default=0.0)
    discount_total = fields.Float(string='Discount Total', digits='Product Price', compute='_compute_amount')
    after_line_discount = fields.Float(string='Subtotal', digits='Product Price', compute='_compute_amount')


    global_discount_fix = fields.Float(string='Discount Fix',digits='Discount' , default=0.0)
    global_discount_amount = fields.Float(string='Discount Amount',digits='Discount' , default=0.0)
    global_discount_total = fields.Float(string='Discount Total', digits='Discount' ,default=0.0)
    after_global_discount = fields.Float(string='After Discount', digits='Discount' ,default=0.0)

    @api.depends('quantity', 'price_unit', 'discount', 'discount_fix', 'global_discount_total')
    def _compute_amount(self):
        for line in self:
            price_amount = line.price_unit * line.quantity
            line.discount_amount = price_amount * (line.discount / 100)
            line.discount_total = (price_amount * (line.discount / 100)) + line.discount_fix
            line.after_line_discount = (line.price_unit * line.quantity) - line.discount_total
            disc = line.global_discount_total +  line.discount_amount + line.discount_fix
            discount = (disc * 100) / (price_amount or 1.0)
            # price = line.price_unit - (line.price_unit * (line.discount / 100))

            # price = line.price_unit * (1 - (discount / 100.0))


            # price -= (line.discount_fix / (line.quantity if line.quantity != 0 else 1))
            # price -= (line.global_discount_total / (line.quantity if line.quantity != 0 else 1))

            # # # taxes = line.tax_ids.compute_all(price, line.move_id.currency_id, line.quantity, product=line.product_id, partner=line.move_id.partner_id)
            # # # line.update({
            # # #     'discount_amount': line.discount_amount ,
            # # #     'discount_total': line.discount_total ,
            # # #     # 'discount': discount,
            # # #     # 'price_tax': round(sum(t.get('amount', 0.0) for t in taxes.get('taxes', [])),3),
            # # #     # 'price_total': taxes['total_included'],
            # # # })



        
# # # # # # # # # # # # # # # # # # # # # # # #     # # # # @api.onchange('price_unit','price_unit','discount','discount_fix','quantity')
# # # # # # # # # # # # # # # # # # # # # # # #     # # # # def _change_price_unit(self):

# # # # # # # # # # # # # # # # # # # # # # # #     # # # #     for line in self:
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #         if not line.product_id:
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #             return False
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #         product_id = line.product_id
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #         minprice = product_id.min_price

# # # # # # # # # # # # # # # # # # # # # # # #     # # # #         price = line.price_unit - (line.price_unit * (line.discount / 100))
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #         price -= (line.discount_fix / (line.quantity if line.quantity != 0 else 1))
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #         if price < minprice:
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #             if line.discount:
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #                 raise ValidationError(_("Unit Price should not be less than Control Price! Minimum = %s  Price = %s Discount=%s%%")% (str(minprice),str(price),str(line.discount_total)))
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #             else:
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #                 raise ValidationError(_("Unit Price should not be less than Control Price! Minimum = %s  Price = %s")% (str(minprice),str(price)))
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #     return


        
# # # # # # # # # # # # # # # # # # # # # # # #     # # # # def _check_price(self):
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #     for line in self:
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #         product_id = line.product_id
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #         minprice = product_id.min_price
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #         price = line.price_unit - (line.price_unit * (line.discount / 100))
  
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #         if price < minprice:
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #             return False
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #     return True

        
# # # # # # # # # # # # # # # # # # # # # # # #     # # # # @api.constrains("product_id", "price_unit", 'discount','discount_fix','quantity')
# # # # # # # # # # # # # # # # # # # # # # # #     # # # # def _check_price(self):
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #     for line in self.sudo():
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #         if line.product_id:
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #             product_id = line.product_id
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #             minprice = product_id.min_price

# # # # # # # # # # # # # # # # # # # # # # # #     # # # #             price = line.price_unit - (line.price_unit * (line.discount / 100))
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #             price -= (line.discount_fix / (line.quantity if line.quantity != 0 else 1))

# # # # # # # # # # # # # # # # # # # # # # # #     # # # #             if price < minprice:
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #                 if line.discount or line.discount_fix:
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #                     raise ValidationError(_("Unit Price should not be less than Control Price! Minimum = %s  Price = %s Discount=%s%%")% (str(minprice),str(price),str(line.discount_total)))
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #                 else:
# # # # # # # # # # # # # # # # # # # # # # # #     # # # #                     raise ValidationError(_("Unit Price should not be less than Control Price! Minimum = %s  Price = %s")% (str(minprice),str(price)))



# # # # # # # # # # # # # # # # # # # # # # # # #############################################################################################################
#   NEW
    def _get_price_total_and_subtotal(self, price_unit=None, quantity=None, discount=None, currency=None, product=None, partner=None, taxes=None, move_type=None):
        self.ensure_one()
        # # quantity=self.quantity if quantity is None else quantity
        # price_unit = price_unit * (1 - (discount / 100.0))
        # price_unit -= (self.discount_fix / (quantity if quantity != 0 else 1))
        # # # # price_unit -= (self.global_discount_total / (quantity if quantity != 0 else 1))

        # # discount += (self.discount_fix / (quantity if quantity != 0 else 1))
        # # discount += (self.global_discount_total / (quantity or 1))
        # # # price_unit = self.price_unit * (1 - (discount / 100.0))


        # # discount_amount = ( price_unit * quantity * discount) / 100  + self.fix_discount + self.global_discount_total
        # # q_price = quantity * price_unit
        # # discount = discount_amount / (q_price or 1) * 100



        return self._get_price_total_and_subtotal_model(
            price_unit= self.price_unit if price_unit is None else price_unit,
            quantity=self.quantity if quantity is None else quantity,
            discount=self.discount if discount is None else discount,
            currency=self.currency_id if currency is None else currency,
            product=self.product_id if product is None else product,
            partner=self.partner_id if partner is None else partner,
            taxes=self.tax_ids if taxes is None else taxes,
            move_type=self.move_id.move_type if move_type is None else move_type,
        )



    # หัวใจหลักในระบบคำนวณ line by line
    @api.model
    def _get_price_total_and_subtotal_model(self, price_unit, quantity, discount, currency, product, partner, taxes, move_type):

        res = {}

        # Compute 'price_subtotal'.
        line_discount_price_unit = price_unit * (1 - (discount / 100.0))
        line_discount_price_unit -= (self.discount_fix / (quantity if quantity != 0 else 1))
        line_discount_price_unit -= (self.global_discount_total / (quantity if quantity != 0 else 1))

        subtotal = quantity * line_discount_price_unit

        # Compute 'price_total'.
        if taxes:
            # taxes_res = taxes._origin.with_context(force_sign=1).compute_all(line_discount_price_unit+self.discount_fix + self.global_discount_total ,
            #     quantity=quantity, currency=currency, product=product, partner=partner, is_refund=move_type in ('out_refund', 'in_refund'))
            
            taxes_res = taxes._origin.with_context(force_sign=1).compute_all(line_discount_price_unit ,
                quantity=quantity, currency=currency, product=product, partner=partner, is_refund=move_type in ('out_refund', 'in_refund'))
            res['price_subtotal'] = taxes_res['total_excluded']
            res['price_total'] = taxes_res['total_included']
        else:
            res['price_total'] = res['price_subtotal'] = subtotal
        #In case of multi currency, round before it's use for computing debit credit
        if currency:
            res = {k: currency.round(v) for k, v in res.items()}
        return res

    def _get_fields_onchange_subtotal(self, price_subtotal=None, move_type=None, currency=None, company=None, date=None):
        self.ensure_one()
        return self._get_fields_onchange_subtotal_model(
            price_subtotal=self.price_subtotal if price_subtotal is None else price_subtotal,
            move_type=self.move_id.move_type if move_type is None else move_type,
            currency=self.currency_id if currency is None else currency,
            company=self.move_id.company_id if company is None else company,
            date=self.move_id.date if date is None else date,
        )



    @api.model
    def _get_fields_onchange_subtotal_model(self, price_subtotal, move_type, currency, company, date):

        if move_type in self.move_id.get_outbound_types():
            sign = 1
        elif move_type in self.move_id.get_inbound_types():
            sign = -1
        else:
            sign = 1

        amount_currency = price_subtotal * sign 
        balance = currency._convert(amount_currency, company.currency_id, company, date or fields.Date.context_today(self))
        return {
            'amount_currency': amount_currency,
            'currency_id': currency.id,
            'debit': balance > 0.0 and balance or 0.0,
            'credit': balance < 0.0 and -balance or 0.0,
        }


# # # # # # # # # # # # # # # # # # # # # # # # # # # #   NEW


    @api.onchange(
        'quantity', 
        'discount',  
        'discount_fix', 
        'price_unit', 
        'tax_ids',
        'global_discount_total',
        'move_id.discount_percent')
    def _onchange_price_subtotal(self):
        for line in self:
            # invoice = line.move_id
            # invoice._recompute_dynamic_lines()
            
            if not line.move_id.is_invoice(include_receipts=True):
                continue
            line.update(line._get_price_total_and_subtotal())
            line.update(line._get_fields_onchange_subtotal())
   


    def _get_fields_onchange_balance(self, quantity=None, discount=None, amount_currency=None, move_type=None, currency=None, taxes=None, price_subtotal=None, force_computation=False):
        self.ensure_one()
        base = self.price_subtotal if price_subtotal is None else price_subtotal
        move = self.move_id
        global_discount_total =  (move.discount_percent/100) * base  

        discount_amount = (((self.discount/100) * base )   +   self.discount_fix + global_discount_total)
        discount = (discount_amount/ (base or 1 )) * 100

        return self._get_fields_onchange_balance_model(
            quantity=self.quantity if quantity is None else quantity,
            discount=self.discount if discount is None else discount,
            amount_currency=self.amount_currency if amount_currency is None else amount_currency,
            move_type=self.move_id.move_type if move_type is None else move_type,
            currency=(self.currency_id or self.move_id.currency_id) if currency is None else currency,
            taxes=self.tax_ids if taxes is None else taxes,
            price_subtotal=self.price_subtotal if price_subtotal is None else price_subtotal,
            force_computation=force_computation,
        )
    



    @api.model
    def _get_fields_onchange_balance_model(self, quantity, discount, amount_currency, move_type, currency, taxes, price_subtotal, force_computation=False):
        # price_unit=self.price_unit if price_unit is None else price_unit
        quantity=self.quantity if quantity is None else quantity
        base = self.amount_currency if amount_currency is None else amount_currency
        move = self.move_id
        global_discount_total =  (move.discount_percent/100) * base  
        discount_amount = (((self.discount/100) * base )   +   self.discount_fix + global_discount_total)
        # discount_amount = (((self.discount/100) * base )   +   self.discount_fix + self.global_discount_total)
        discount = (discount_amount/ (base or 1 )) * 100

        # # price_unit = price_unit * (1 - (discount / 100.0))
        # # price_unit -= (self.fix_discount / (quantity if quantity != 0 else 1))



        if move_type in self.move_id.get_outbound_types():
            sign = 1
        elif move_type in self.move_id.get_inbound_types():
            sign = -1
        else:
            sign = 1
        amount_currency *= sign

        if not force_computation and currency.is_zero(amount_currency - price_subtotal):
            return {}

        taxes = taxes.flatten_taxes_hierarchy()
        if taxes and any(tax.price_include for tax in taxes):

            force_sign = -1 if move_type in ('out_invoice', 'in_refund', 'out_receipt') else 1
            taxes_res = taxes._origin.with_context(force_sign=force_sign).compute_all(amount_currency, currency=currency, handle_price_include=False)
            for tax_res in taxes_res['taxes']:
                tax = self.env['account.tax'].browse(tax_res['id'])
                if tax.price_include:
                    amount_currency += tax_res['amount']


        discount_factor = 1 - (discount / 100.0)
        if amount_currency and discount_factor:
            # discount != 100%
            vals = {
                'quantity': quantity or 1.0,
                # # 'price_unit': amount_currency / discount_factor / (quantity or 1.0),
            }
        elif amount_currency and not discount_factor:
            # discount == 100%
            vals = {
                'quantity': quantity or 1.0,
                'discount': 0.0,
                'price_unit': amount_currency / (quantity or 1.0),
            }
        elif not discount_factor:
            # balance of line is 0, but discount  == 100% so we display the normal unit_price
            vals = {}
        else:
            # balance is 0, so unit price is 0 as well
            vals = {'price_unit': 0.0}
        return vals
        

   

