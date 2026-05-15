from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.addons import decimal_precision as dp
import time
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT
#forbidden fields
INTEGRITY_HASH_MOVE_FIELDS = ('date', 'journal_id', 'company_id')
INTEGRITY_HASH_LINE_FIELDS = ('debit', 'credit', 'account_id', 'partner_id')


class KsGlobalDiscountInvoice(models.Model):
    _inherit = "account.move"

    currency_ex_rate = fields.Float('Exchange rate',
                                           readonly=True,
                                           states={'draft': [('readonly', False)],
                                                   'sent': [('readonly', False)]})

    discount_percent = fields.Float(string='Discount (%)', digits=dp.get_precision('Discount'), default=0.0)
    discount_amount = fields.Monetary(string='Discount Amount',
                                         readonly=True,
                                         compute='_compute_amount', compute_sudo = True ,
                                         store=True, track_visibility='onchange')
    discount_fix = fields.Monetary(string='Discount Fix', digits=dp.get_precision('Discount'), default=0.0)
    discount_total = fields.Monetary(string='Discount Total',
                                         readonly=True,
                                         compute='_compute_amount', compute_sudo = True ,
                                         store=True, track_visibility='onchange')
    after_discount = fields.Monetary(string='Subtotal',
                                         readonly=True,
                                         compute='_compute_amount', compute_sudo = True ,
                                         store=True, track_visibility='always')





    ks_global_discount_type = fields.Selection([
        ('percent', 'Percentage'),
        ('amount', 'Amount')],
        string='After-Tax Discount Type',
        readonly=True,
        states={'draft': [('readonly', False)],
                'sent': [('readonly', False)]},
        default='percent')
    ks_global_discount_rate = fields.Float('Discount',
                                           readonly=True,
                                           states={'draft': [('readonly', False)],
                                                   'sent': [('readonly', False)]})
    ks_amount_discount = fields.Monetary(string='Universal Discount',
                                         readonly=True,
                                         compute='_compute_amount', compute_sudo = True ,
                                         store=True, track_visibility='always')
    ks_enable_discount = fields.Boolean(compute='ks_verify_discount')
    ks_sales_discount_account_id = fields.Integer(compute='ks_verify_discount')
    ks_purchase_discount_account_id = fields.Integer(compute='ks_verify_discount')

    @api.depends('company_id.ks_enable_discount')
    def ks_verify_discount(self):
        for rec in self:
            rec.ks_enable_discount = rec.company_id.ks_enable_discount
            rec.ks_sales_discount_account_id = rec.company_id.ks_sales_discount_account.id
            rec.ks_purchase_discount_account_id = rec.company_id.ks_purchase_discount_account.id

    # 1. tax_line_ids is replaced with tax_line_id. 2. api.mulit is also removed.
    @api.depends(

        'line_ids.debit',
        'line_ids.credit',
        'line_ids.currency_id',
        'line_ids.amount_currency',
        'line_ids.amount_residual',
        'line_ids.amount_residual_currency',
        'line_ids.payment_id.state',
        'ks_global_discount_type',
        'discount_percent','discount_fix',
        'currency_rate_invert',
        'ks_global_discount_rate')
    def _compute_amount(self):
        super(KsGlobalDiscountInvoice, self)._compute_amount()
        for rec in self:
            # if not ('ks_global_tax_rate' in rec):
            amount_untaxed = amount_tax  = discount_amount = discount_total = 0.0
            base = sum(o.after_line_discount for o in rec.invoice_line_ids)
            # # base = rec.amount_untaxed 
            discount_amount = base * (rec.discount_percent / 100)

            rec.discount_amount = discount_amount
            rec.discount_total = discount_amount + rec.discount_fix
            rec.after_discount = rec.amount_untaxed 
            # rec.compute_taxes()
            rec.ks_calculate_discount()
            sign = rec.type in ['in_refund', 'out_refund'] and -1 or 1
            rec.amount_total_company_signed = rec.amount_total * sign
            rec.amount_total_signed = rec.amount_total * sign


    def ks_calculate_discount(self):
        for rec in self:
            if rec.ks_global_discount_type == "amount":
                rec.ks_amount_discount = rec.ks_global_discount_rate if rec.after_discount > 0 else 0
            elif rec.ks_global_discount_type == "percent":
                if rec.ks_global_discount_rate != 0.0:
                    rec.ks_amount_discount = (rec.after_discount + rec.amount_tax) * rec.ks_global_discount_rate / 100
                else:
                    rec.ks_amount_discount = 0
            elif not rec.ks_global_discount_type:
                rec.ks_global_discount_rate = 0
                rec.ks_amount_discount = 0

            rec.amount_total = rec.amount_tax + rec.after_discount - rec.ks_amount_discount
            # # # rec.ks_update_universal_discount()
            # rec.compute_taxes()
            rec._onchange_recompute_dynamic_lines()




    @api.onchange('discount_percent', 'discount_amount', 'discount_fix', 'discount_total', 'invoice_line_ids', 'amount_untaxed')
    def _onchange_discount(self):
        for obj in self:
            # # # # obj.discount_amount = obj.amount_untaxed * (obj.discount_percent / 100)
            # # # # obj.discount_total = obj.discount_amount + obj.discount_fix
            base = sum(o.after_line_discount for o in obj.invoice_line_ids)

            discount_amount = base * (obj.discount_percent / 100)
            # raise UserError(_("Please sxxxxxxxxxxxxxxxxxxxxxxxxx"))
            
            # obj.discount_amount = discount_amount
            # discount_fix = obj.discount_fix * ((base / obj.amount_untaxed) if obj.amount_untaxed else 0)

            for line in obj.invoice_line_ids:
                # factor = (line.after_global_discount / obj.after_discount) if obj.after_discount else 1
                factor = (obj.discount_total / base) if base else 0
                # global_discount_amount = discount_amount * factor
                # global_discount_fix = obj.discount_fix * factor
                # global_discount_total = global_discount_amount + global_discount_fix
                # after_global_discount = line.after_line_discount - global_discount_total


                global_discount_amount = line.after_line_discount * factor
                # global_discount_fix = obj.discount_fix * factor
                # global_discount_total = global_discount_amount + global_discount_fix
                # after_global_discount = line.after_line_discount - global_discount_total

                line.update({
                    # 'global_discount_amount': round(global_discount_amount,2) ,
                    # 'global_discount_fix': round(global_discount_fix,2) ,
                    'global_discount_total': global_discount_amount ,
                    # 'after_global_discount': after_global_discount,
                })

                
                
                

                if not line.move_id.is_invoice(include_receipts=True):
                    continue


                line.update(line._get_price_total_and_subtotal())
                line.update(line._get_fields_onchange_subtotal())
            
            self._recompute_tax_lines()
            # obj._onchange_recompute_dynamic_lines()


            # if not self.manual_vat:
     
            #     self.vat_lines.unlink()
            #     invoice = obj
            #     account_tax_line_obj = self.env['account.tax.line']

            #     tax_grouped = invoice.get_taxes_values()

            #     # Create new tax lines
            #     for tax in tax_grouped.values():

            #         tax.update({
            #             "partner_id": invoice.partner_id and invoice.partner_id.id or False,
            #             "date": invoice.date_posted and invoice.date_posted or time.strftime(DEFAULT_SERVER_DATETIME_FORMAT),
            #             # "date": invoice.invoice_date and invoice.invoice_date or time.strftime(DEFAULT_SERVER_DATETIME_FORMAT),
            #             "branch_id": invoice.branch_id and invoice.branch_id.id or False,
            #             "ref": invoice.ref  or False,

            #         })
            #         account_tax_line_obj.create(tax)


    def _update_global_discount(self):
        for obj in self:
            base = sum(o.after_line_discount for o in obj.invoice_line_ids)
            # raise UserError(_("Please sxxxxxxxxxxOOOOxxxxxxxxxxxxxxx"))
            # obj.
            for line in obj.invoice_line_ids:
                factor = (obj.discount_total / base) if base else 0
                global_discount_amount = line.after_line_discount * factor
                line.update({
                    'global_discount_total': global_discount_amount ,
                    # 'price_subtotal':line.price_subtotal - global_discount_amount ,
                })
                
                # # # if not line.move_id.is_invoice(include_receipts=True):
                # # #     continue
                # # # line.update(line._get_price_total_and_subtotal())
                # # # line.update(line._get_fields_onchange_subtotal())
            # obj._recompute_tax_lines()
    # # # @api.onchange('lines','lines.amount')
    # # # def _onchange_lines(self):
    # # #     taxes = []
    # # #     account_tax_line_obj = self.env['account.tax.line']

    # # #     if self.vat_lines:
    # # #         self.vat_lines.unlink()
    # # #         return


    # # #     reverse_taxes = self.get_taxes_values()
    # # #     for tax in reverse_taxes:
    # # #         account_tax_line_obj.create(tax)
    # # #         taxes = self._get_taxes_amortized(tax)
    # # #     wht = self._get_wht_amortized()
    # # #     wht = account_tax_line_obj.group_partner(wht, self.currency_id)

    # # #     if [acc.get("account_id") for acc in wht if not acc.get("account_id")]:
    # # #         raise UserError(_("Please select account in WHT Taxes."))

    # # #     taxes = account_tax_line_obj.group_partner(taxes, self.currency_id)
    # # #     invoices = [i.invoice_id.id for i in self.lines if i.invoice_id]
    # # #     if invoices and not self.manual_vat:
    # # #         self.vat_lines = reverse_taxes + taxes
    # # #     if not self.manual_vat:
    # # #         taxes = []
    # # #         self.vat_lines.unlink()
    # # #         for tax in wht:
    # # #             taxes.append((0, 0, tax))
    # # #         self.wht_lines = taxes
    # # #     return

    @api.constrains('ks_global_discount_rate')
    def ks_check_discount_value(self):
        if self.ks_global_discount_type == "percent":
            if self.ks_global_discount_rate > 100 or self.ks_global_discount_rate < 0:
                raise ValidationError('You cannot enter percentage value greater than 100.')
        else:
            if self.ks_global_discount_rate < 0 or self.amount_untaxed < 0:
                raise ValidationError(
                    'You cannot enter discount amount greater than actual cost or value lower than 0.')

    @api.model
    def _prepare_refund(self, invoice, date_invoice=None, date=None, description=None, journal_id=None):
        ks_res = super(KsGlobalDiscountInvoice, self)._prepare_refund(invoice, date_invoice=None, date=None,
                                                                      description=None, journal_id=None)
        ks_res['ks_global_discount_rate'] = self.ks_global_discount_rate
        ks_res['ks_global_discount_type'] = self.ks_global_discount_type
        return ks_res

    def ks_update_universal_discount(self):
        """This Function Updates the Universal Discount through Sale Order"""
        for rec in self:
            already_exists = self.line_ids.filtered(
                lambda line: line.name and line.name.find('Universal Discount') == 0)
            terms_lines = self.line_ids.filtered(
                lambda line: line.account_id.user_type_id.type in ('receivable', 'payable'))
            other_lines = self.line_ids.filtered(
                lambda line: line.account_id.user_type_id.type not in ('receivable', 'payable'))
            if already_exists:
                
                amount = rec.ks_amount_discount
                if rec.ks_sales_discount_account_id \
                        and (rec.type == "out_invoice"
                             or rec.type == "out_refund") \
                        and amount > 0:
                    if rec.type == "out_invoice":
                        already_exists.update({
                            'debit': amount > 0.0 and amount or 0.0,
                            'credit': amount < 0.0 and -amount or 0.0,
                        })
                    else:
                        already_exists.update({
                            'debit': amount < 0.0 and -amount or 0.0,
                            'credit': amount > 0.0 and amount or 0.0,
                        })
                if rec.ks_purchase_discount_account_id \
                        and (rec.type == "in_invoice"
                             or rec.type == "in_refund") \
                        and amount > 0:
                    if rec.type == "in_invoice":
                        already_exists.update({
                            'debit': amount < 0.0 and -amount or 0.0,
                            'credit': amount > 0.0 and amount or 0.0,
                        })
                    else:
                        already_exists.update({
                            'debit': amount > 0.0 and amount or 0.0,
                            'credit': amount < 0.0 and -amount or 0.0,
                        })
                total_balance = sum(other_lines.mapped('balance'))
                
                total_amount_currency = sum(other_lines.mapped('amount_currency'))

                if not sum(terms_lines.mapped('debit')) == rec.amount_total_signed:
                    #  0.0 ---  -3210.0 
                    # raise ValidationError(' %s ---  %s ' % (sum(terms_lines.mapped('debit'))  ,rec.amount_total_signed,))
                    discount_percent = 0.0
                    total_discount = 0.0
           
                    for record in range(0, len(terms_lines)):
                        if len(self.invoice_payment_term_id.line_ids) >= len(terms_lines):
                            if self.invoice_payment_term_id.line_ids[record].value_amount:
                                total_discount += self.invoice_payment_term_id.line_ids[record].value_amount
                            else:
                                discount_percent = 100 - total_discount
                            terms_lines[record].update({
                                'amount_currency': -total_amount_currency,
                                'debit': (self.amount_total * (self.invoice_payment_term_id.line_ids[
                                                                   record].value_amount if not discount_percent else discount_percent) / 100) if total_balance < 0.0 else 0.0,
                                'credit': ((self.amount_total * self.invoice_payment_term_id.line_ids[
                                    record].value_amount) / 100) if total_balance > 0.0 else 0.0
                            })

                        else:
                            terms_lines[record].update({
                                'amount_currency': -total_amount_currency,
                                'debit': self.amount_total if total_balance < 0.0 else 0.0,
                                'credit': self.amount_total if total_balance > 0.0 else 0.0
                            })
                            # raise ValidationError(' %s -zzzzzzzzzzz--  %s ' % (total_balance ,total_amount_currency ,))
                else:

                    for record in terms_lines:
                        if rec.ks_global_discount_type == "percent":
                            record.update({
                                'amount_currency': -total_amount_currency,
                                'debit': (record.debit - ((
                                                                  record.debit * self.ks_global_discount_rate) / 100)) if total_balance < 0.0 else 0.0,
                                'credit': (record.credit - ((
                                                                    record.credit * self.ks_global_discount_rate) / 100)) if total_balance > 0.0 else 0.0
                            })
                        else:
                            discount = rec.ks_global_discount_rate / len(terms_lines)
                            record.update({
                                'amount_currency': -total_amount_currency,
                                'debit': (record.debit - discount) if total_balance < 0.0 else 0.0,
                                'credit': (record.credit - discount) if total_balance > 0.0 else 0.0
                            })
            if not already_exists and rec.ks_global_discount_rate > 0:
                in_draft_mode = self != self._origin
                if not in_draft_mode and rec.type == 'out_invoice':

                    # insert/ update   discout move line  ไม่มีปัญหา
                    rec._recompute_universal_discount_lines()
                print()

    @api.onchange('ks_global_discount_rate', 'ks_global_discount_type', 'line_ids')
    def _recompute_universal_discount_lines(self):
        """This Function Create The General Entries for Universal Discount"""
        for rec in self:
            type_list = ['out_invoice', 'out_refund', 'in_invoice', 'in_refund']
            if rec.ks_global_discount_rate > 0 and rec.type in type_list:
                if rec.is_invoice(include_receipts=True):
                    in_draft_mode = self != self._origin
                    ks_name = "Universal Discount "
                    if rec.ks_global_discount_type == "amount":
                        ks_value = "of amount #" + str(self.ks_global_discount_rate)
                    elif rec.ks_global_discount_type == "percent":
                        ks_value = " @" + str(self.ks_global_discount_rate) + "%"
                    else:
                        ks_value = ''
                    ks_name = ks_name + ks_value
                    #           ("Invoice No: " + str(self.ids)
                    #            if self._origin.id
                    #            else (self.display_name))
                    terms_lines = self.line_ids.filtered(
                        lambda line: line.account_id.user_type_id.type in ('receivable', 'payable'))
                    already_exists = self.line_ids.filtered(
                        lambda line: line.name and line.name.find('Universal Discount') == 0)
                    if already_exists:
                        amount = self.ks_amount_discount
                        if self.ks_sales_discount_account_id \
                                and (self.type == "out_invoice"
                                     or self.type == "out_refund"):
                            if self.type == "out_invoice":
                                already_exists.update({
                                    'name': ks_name,
                                    'debit': amount > 0.0 and amount or 0.0,
                                    'credit': amount < 0.0 and -amount or 0.0,
                                })
                            else:
                                already_exists.update({
                                    'name': ks_name,
                                    'debit': amount < 0.0 and -amount or 0.0,
                                    'credit': amount > 0.0 and amount or 0.0,
                                })
                        if self.ks_purchase_discount_account_id \
                                and (self.type == "in_invoice"
                                     or self.type == "in_refund"):
                            if self.type == "in_invoice":
                                already_exists.update({
                                    'name': ks_name,
                                    'debit': amount < 0.0 and -amount or 0.0,
                                    'credit': amount > 0.0 and amount or 0.0,
                                })
                            else:
                                already_exists.update({
                                    'name': ks_name,
                                    'debit': amount > 0.0 and amount or 0.0,
                                    'credit': amount < 0.0 and -amount or 0.0,
                                })
                    else:
                        new_tax_line = self.env['account.move.line']
                        create_method = in_draft_mode and \
                                        self.env['account.move.line'].new or \
                                        self.env['account.move.line'].create

                        if self.ks_sales_discount_account_id \
                                and (self.type == "out_invoice"
                                     or self.type == "out_refund"):
                            amount = self.ks_amount_discount
                            dict = {
                                'move_name': self.name,
                                'name': ks_name,
                                'price_unit': self.ks_amount_discount,
                                'quantity': 1,
                                'debit': amount < 0.0 and -amount or 0.0,
                                'credit': amount > 0.0 and amount or 0.0,
                                'account_id': self.ks_sales_discount_account_id,
                                'move_id': self._origin,
                                'date': self.date,
                                'exclude_from_invoice_tab': True,
                                'partner_id': terms_lines.partner_id.id,
                                'company_id': terms_lines.company_id.id,
                                'company_currency_id': terms_lines.company_currency_id.id,
                            }
                            if self.type == "out_invoice":
                                dict.update({
                                    'debit': amount > 0.0 and amount or 0.0,
                                    'credit': amount < 0.0 and -amount or 0.0,
                                })
                            else:
                                dict.update({
                                    'debit': amount < 0.0 and -amount or 0.0,
                                    'credit': amount > 0.0 and amount or 0.0,
                                })
                            if in_draft_mode:
                                self.line_ids += create_method(dict)
                                # Updation of Invoice Line Id
                                duplicate_id = self.invoice_line_ids.filtered(
                                    lambda line: line.name and line.name.find('Universal Discount') == 0)
                                self.invoice_line_ids = self.invoice_line_ids - duplicate_id
                            else:
                                dict.update({
                                    'price_unit': 0.0,
                                    'debit': 0.0,
                                    'credit': 0.0,
                                })
                                self.line_ids = [(0, 0, dict)]

                        if self.ks_purchase_discount_account_id \
                                and (self.type == "in_invoice"
                                     or self.type == "in_refund"):
                            amount = self.ks_amount_discount
                            dict = {
                                'move_name': self.name,
                                'name': ks_name,
                                'price_unit': self.ks_amount_discount,
                                'quantity': 1,
                                'debit': amount > 0.0 and amount or 0.0,
                                'credit': amount < 0.0 and -amount or 0.0,
                                'account_id': self.ks_purchase_discount_account_id,
                                'move_id': self.id,
                                'date': self.date,
                                'exclude_from_invoice_tab': True,
                                'partner_id': terms_lines.partner_id.id,
                                'company_id': terms_lines.company_id.id,
                                'company_currency_id': terms_lines.company_currency_id.id,
                            }

                            if self.type == "in_invoice":
                                dict.update({
                                    'debit': amount < 0.0 and -amount or 0.0,
                                    'credit': amount > 0.0 and amount or 0.0,
                                })
                            else:
                                dict.update({
                                    'debit': amount > 0.0 and amount or 0.0,
                                    'credit': amount < 0.0 and -amount or 0.0,
                                })
                            self.line_ids += create_method(dict)
                            # updation of invoice line id
                            duplicate_id = self.invoice_line_ids.filtered(
                                lambda line: line.name and line.name.find('Universal Discount') == 0)
                            self.invoice_line_ids = self.invoice_line_ids - duplicate_id

                    if in_draft_mode:
                        # Update the payement account amount
                        terms_lines = self.line_ids.filtered(
                            lambda line: line.account_id.user_type_id.type in ('receivable', 'payable'))
                        other_lines = self.line_ids.filtered(
                            lambda line: line.account_id.user_type_id.type not in ('receivable', 'payable'))
                        total_balance = sum(other_lines.mapped('balance'))
                        total_amount_currency = sum(other_lines.mapped('amount_currency'))
                        for record in terms_lines:
                            if rec.ks_global_discount_type == "percent":
                                record.update({
                                    'amount_currency': -total_amount_currency,
                                    'debit': -(record.price_total - ((
                                                                             record.price_total * rec.ks_global_discount_rate) / 100)) if total_balance < 0.0 else 0.0,
                                    'credit': record.price_total - ((
                                                                            record.price_total * rec.ks_global_discount_rate) / 100) if total_balance > 0.0 else 0.0
                                })
                            elif rec.ks_global_discount_type == "amount":
                                discount = rec.ks_global_discount_rate / len(terms_lines)
                                record.update({
                                    'amount_currency': -total_amount_currency,
                                    'debit': -(record.price_total + discount) if total_balance < 0.0 else 0.0,
                                    'credit': record.price_total + discount if total_balance > 0.0 else 0.0
                                })
                    else:
                        terms_lines = self.line_ids.filtered(
                            lambda line: line.account_id.user_type_id.type in ('receivable', 'payable'))
                        other_lines = self.line_ids.filtered(
                            lambda line: line.account_id.user_type_id.type not in ('receivable', 'payable'))
                        already_exists = self.line_ids.filtered(
                            lambda line: line.name and line.name.find('Universal Discount') == 0)
                        total_balance = sum(other_lines.mapped('balance')) + amount
                        total_amount_currency = sum(other_lines.mapped('amount_currency'))
                        line_ids = []
                        dict1 = {
                            'debit': amount > 0.0 and amount or 0.0,
                            'credit': amount < 0.0 and -amount or 0.0,
                        }
                        line_ids.append((1, already_exists.id, dict1))
                        dict2 = {
                            'debit': total_balance < 0.0 and -total_balance or 0.0,
                            'credit': total_balance > 0.0 and total_balance or 0.0,
                        }
                        # for records in already_exists:
                        #     records.update(dict1)
                        for record in terms_lines:
                            if rec.ks_global_discount_type == "percent":
                                dict2 = {
                                    'amount_currency': -total_amount_currency,
                                    'debit': -(record.price_total - ((
                                                                             record.price_total * rec.ks_global_discount_rate) / 100)) if total_balance < 0.0 else 0.0,
                                    'credit': record.price_total - ((
                                                                            record.price_total * rec.ks_global_discount_rate) / 100) if total_balance > 0.0 else 0.0
                                }
                            elif rec.ks_global_discount_type == "amount":
                                discount = rec.ks_global_discount_rate / len(terms_lines)
                                dict2 = {
                                    'amount_currency': -total_amount_currency,
                                    'debit': -(
                                            record.price_total + discount) if total_balance < 0.0 else 0.0,
                                    'credit': record.price_total + discount if total_balance > 0.0 else 0.0
                                }
                            line_ids.append((1, record.id, dict2))
                        # self.line_ids = [(1, already_exists.id, dict1), (1, terms_lines.id, dict2)]
                        self.line_ids = line_ids

            elif self.ks_global_discount_rate <= 0:
                already_exists = self.line_ids.filtered(
                    lambda line: line.name and line.name.find('Universal Discount') == 0)
                if already_exists:
                    self.line_ids -= already_exists
                    terms_lines = self.line_ids.filtered(
                        lambda line: line.account_id.user_type_id.type in ('receivable', 'payable'))
                    other_lines = self.line_ids.filtered(
                        lambda line: line.account_id.user_type_id.type not in ('receivable', 'payable'))
                    total_balance = sum(other_lines.mapped('balance'))
                    total_amount_currency = sum(other_lines.mapped('amount_currency'))
                    terms_lines.update({
                        'amount_currency': -total_amount_currency,
                        'debit': total_balance < 0.0 and -total_balance or 0.0,
                        'credit': total_balance > 0.0 and total_balance or 0.0,
                    })



    @api.onchange('invoice_line_ids')
    def _onchange_invoice_line_ids(self):
        current_invoice_lines = self.line_ids.filtered(lambda line: not line.exclude_from_invoice_tab)
        bundle_invoice_lines = self.invoice_line_ids.filtered(lambda line: line.product_id.sh_is_bundle)
        others_lines = self.line_ids - current_invoice_lines
        if others_lines and current_invoice_lines - self.invoice_line_ids:
            others_lines[0].recompute_tax_line = True
        self.line_ids = others_lines + self.invoice_line_ids  #- bundle_invoice_lines
        self._onchange_recompute_dynamic_lines()



    ######kitcle โมฯ จากโมดูล  account_invoice_fixed_discount  
    # # def _recompute_tax_lines(self, recompute_tax_base_amount=False):
    # #     vals = {}
    # #     for line in self.invoice_line_ids.filtered(lambda line: line.discount or line.fix_discount or line.global_discount_total):

    # #         line.update({"fix_discount": line.fix_discount + line.global_discount_total })
    # #     res = super(KsGlobalDiscountInvoice, self)._recompute_tax_lines(
    # #             recompute_tax_base_amount=recompute_tax_base_amount
    # #         )
    # #     for line in vals.keys():
    # #         line.update(vals[line])
    # #     return res



    # def _check_balanced(self):
    #     ''' Assert the move is fully balanced debit = credit.
    #     An error is raised if it's not the case.
    #     '''
    #     moves = self.filtered(lambda move: move.line_ids)
    #     if not moves:
    #         return

    #     self.env['account.move.line'].flush(['debit', 'credit', 'move_id'])
    #     self.env['account.move'].flush(['journal_id'])
    #     self._cr.execute('''
    #         SELECT line.move_id, ROUND(SUM(debit - credit), currency.decimal_places)
    #         FROM account_move_line line
    #         JOIN account_move move ON move.id = line.move_id
    #         JOIN account_journal journal ON journal.id = move.journal_id
    #         JOIN res_company company ON company.id = journal.company_id
    #         JOIN res_currency currency ON currency.id = company.currency_id
    #         WHERE line.move_id IN %s
    #         GROUP BY line.move_id, currency.decimal_places
    #         HAVING ROUND(SUM(debit - credit), currency.decimal_places) != 0.0;
    #     ''', [tuple(self.ids)])

    #     query_res = self._cr.fetchall()
    #     if query_res:
   
    #         ids = [res[0] for res in query_res]
    #         sums = [res[1] for res in query_res]
    #         raise UserError(_("Cannot create unbalanced journal entry. Ids: %s\nDifferences debit - credit: %s") % (ids, sums))

    @api.model
    def create(self, vals):
        rec = super(KsGlobalDiscountInvoice, self).create(vals)
        if rec.invoice_line_ids:
            rec.compute_taxes()
            # rec._onchange_discount()
        return rec



class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    display_name = fields.Char(related = "name",size=60,string="Label")


    price_amount = fields.Monetary(string='Amount')
    discount_amount = fields.Monetary(string='Discount Amount', digits=dp.get_precision('Discount'))
    discount_fix = fields.Monetary(string='Discount Amount', digits=dp.get_precision('Discount'), default=0.0)
    # fix_discount = fields.Monetary(string='Discount Fix', digits=dp.get_precision('Discount'), default=0.0)
    fix_discount = fields.Float(string='Discount (Fix)', digits='Discount', default=0.0)

    discount_total = fields.Monetary(string='Discount Total', digits=dp.get_precision('Discount'))
    after_line_discount = fields.Monetary(string='Subtotal', digits=dp.get_precision('Discount'), compute='_compute_amount')

    global_discount_fix = fields.Monetary(string='Discount Fix', default=0.0)
    global_discount_amount = fields.Monetary(string='Discount Amount', default=0.0)
    global_discount_total = fields.Monetary(string='Discount Total', default=0.0)
    after_global_discount = fields.Monetary(string='After Discount', default=0.0)

    # @api.depends('product_uom_qty', 'price_unit', 'tax_id', 'discount', 'discount_fix', 'global_discount_total','sh_sec_qty')
    @api.depends('quantity', 'price_unit', 'tax_ids', 'discount', 'fix_discount', 'global_discount_total')
    def _compute_amount(self):
        for line in self:
            price_amount = discount_amount = discount_total = after_line_discount = 0.0
            price_amount = line.price_unit * line.quantity
            discount_amount = price_amount * (line.discount / 100)
            discount_total = discount_amount + line.fix_discount
            after_line_discount = price_amount - line.discount_total
            # price = line.price_unit - (line.price_unit * (line.discount / 100))
            # price -= (line.fix_discount / (line.quantity if line.quantity != 0 else 1))
            # price -= (line.global_discount_total / (line.quantity if line.quantity != 0 else 1))
            # taxes = line.tax_ids.compute_all(price, line.currency_id, line.quantity, product=line.product_id, partner=line.partner_id)
            line.update({
                # 'discount_amount': discount_amount ,
                # 'discount_total': discount_total ,
                'after_line_discount': after_line_discount ,

                # 'price_subtotal': taxes['total_excluded'],
                # 'price_tax': sum(t.get('amount', 0.0) for t in taxes.get('taxes', [])),
                # 'price_total': taxes['total_included'],
            })




    def button_detail(self):
        self.ensure_one()
        return {
            'name': _('Description'),
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'account.move.line',
            'view_id': self.env.ref('universal_discount.view_account_move_line_edit').id,
            'type': 'ir.actions.act_window',
            'res_id': self.id,
            'target': 'new',
            'tag': 'reload',
        }     


#############################################################################################################
#   NEW
    # # # # # # @api.model
    # # # # # # def _get_price_total_and_subtotal_model(
    # # # # # #     self,
    # # # # # #     price_unit,
    # # # # # #     quantity,
    # # # # # #     discount,
    # # # # # #     currency,
    # # # # # #     product,
    # # # # # #     partner,
    # # # # # #     taxes,
    # # # # # #     move_type,
    # # # # # #     fix_discount,   
    # # # # # # ):
    # # # # # #     # price_unit = price_unit * (1 - (discount / 100.0))
    # # # # # #     # discount = (self.fix_discount / price_unit) * 100 or 0.00
    # # # # # #     fix_discount += self.global_discount_total
    # # # # # #     # raise UserError(_(" self.fix_discount %s     fix_discount %s global_discount_total %s .") % (self.fix_discount,fix_discount,self.global_discount_total,))
    # # # # # #     return super(AccountMoveLine, self)._get_price_total_and_subtotal_model(
    # # # # # #         price_unit, quantity, discount, currency, product, partner, taxes, move_type,fix_discount
    # # # # # #     )



# # # #   NEW


    @api.onchange('quantity', 'discount',  'fix_discount'  , 'price_unit', 'tax_ids')
    def _onchange_price_subtotal(self):
        for line in self:
            if not line.move_id.is_invoice(include_receipts=True):
                continue

            line.update(line._get_price_total_and_subtotal())
            line.update(line._get_fields_onchange_subtotal())



    # # # # # # # @api.model
    # # # # # # # def _get_price_total_and_subtotal_model(
    # # # # # # #     self,
    # # # # # # #     price_unit,
    # # # # # # #     quantity,
    # # # # # # #     discount,
    # # # # # # #     currency,
    # # # # # # #     product,
    # # # # # # #     partner,
    # # # # # # #     taxes,
    # # # # # # #     move_type,
    # # # # # # # ):
    # # # # # # #     if self.fix_discount != 0:
    # # # # # # #         disc = discount
    # # # # # # #         discount = (discount * price_unit/100) + self.fix_discount  if price_unit !=0 else 0
    # # # # # # #         # raise UserError(_("self.fix_discount   %s disc %s   discount  %s  price_unit %s .") % (self.fix_discount ,disc ,discount ,price_unit,))
    # # # # # # #         discount = (discount / price_unit) * 100  if price_unit !=0 else 0

    # # # # # # #         price_unit = price_unit * (1 - (discount / 100.0))   #----------->1100
    # # # # # # #         # discount = disc
    # # # # # # #         raise UserError(_("self.fix_discount   %s disc %s   discount  %s  price_unit %s .") % (self.fix_discount ,disc ,discount ,price_unit,))
            
    # # # # # # #         # self.fix_discount   100.0  discount  10.01  price_unit 8999.0 .
    # # # # # # #     return super(AccountMoveLine, self)._get_price_total_and_subtotal_model(
    # # # # # # #         price_unit, quantity, discount, currency, product, partner, taxes, move_type
    # # # # # # #     )

    @api.model
    def _get_fields_onchange_balance_model(
        self,
        quantity,
        discount,
        balance,
        move_type,
        currency,
        taxes,
        price_subtotal,
        force_computation=False,
    ):

        discount = (discount * self.price_unit) + self.fix_discount + self.global_discount_total  if self.price_unit !=0 else 0
        discount = (discount / self.price_unit)  if self.price_unit !=0 else 0
        # discount = (self.fix_discount / (quantity if quantity != 0 else 1))
        return super(AccountMoveLine, self)._get_fields_onchange_balance_model(
            quantity,
            discount,
            balance,
            move_type,
            currency,
            taxes,
            price_subtotal,
            force_computation=force_computation,
        )

    @api.model_create_multi
    def create(self, vals_list):
        prev_discount = []
        for vals in vals_list:
            if vals.get("fix_discount"):
                prev_discount.append(
                    {"fix_discount": vals.get("fix_discount")}
                )
                # fix_discount = (  vals.get("fix_discount") / vals.get("price_unit") ) * 100
                # vals.update({"discount": fix_discount, "fix_discount": 0.00})
            elif vals.get("discount"):
                prev_discount.append({"discount": vals.get("discount")})
        res = super(AccountMoveLine, self).create(vals_list)
        i = 0
        for rec in res:
            if rec.discount and prev_discount:
                rec.write(prev_discount[i])
                i += 1
        return res
