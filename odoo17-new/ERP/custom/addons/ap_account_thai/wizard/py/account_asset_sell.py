# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from dateutil.relativedelta import *
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
from datetime import *
import calendar
import time

class FixedAssetSell(models.TransientModel):
    _name = "account.fixed.asset.sell"
    _string = "Sell Asset"

    def _get_id(self):
        return self._context.get('action_id')

    @api.multi
    @api.depends('asset_id','sale_date')
    def get_amount_depr_accum(self):
        amount_depr_accum = 0.0
        amount_net_value = 0.0
        asset_id = self._context.get('action_id')
        assets = self.env['account.asset.asset'].browse(asset_id)
        date = self.sale_date
        asset_month_line_obj = self.env['account.asset.depreciation.line']
        if date >= assets.date_stop:
            asset_month_line_id = asset_month_line_obj.search(
                                        [ ('asset_id','=',assets.id)
                                        , ('compute_type','=','accounting')
                                        , ('date_from','<=',assets.date_stop)
                                        , ('date_to','>=',assets.date_stop)])
            amount_depr_accum = round(asset_month_line_id.depreciated_value,2)
            amount_net_value = round(asset_month_line_id.remaining_value,2)
        else:
            #
            asset_month_line_id = asset_month_line_obj.search(
                                            [ ('asset_id','=',assets.id)
                                            , ('compute_type','=','accounting')
                                            , ('date_from','<=',date)
                                            , ('date_to','>=',date)])
            if asset_month_line_id:
                #date_start = (datetime.strptime(asset_month_line_id.date_from,"%Y-%m-%d"))
                date_start = (datetime.strptime(assets.date_actual_start, "%Y-%m-%d"))
                date_stop = (datetime.strptime(date,"%Y-%m-%d"))
                num_of_day = (date_stop - date_start).days +1
                #if num_of_day == 0:
                    #num_of_day += 1
                depr_per_day = asset_month_line_id.amount/asset_month_line_id.num_of_day
                depr = (depr_per_day*num_of_day)
                amount_depr_accum = round(depr + assets.balance_begin,2)
                amount_net_value = round(assets.price_computed - amount_depr_accum,2)
        self.amount_per_day = amount_depr_accum
        self.remaining_value = amount_net_value

    @api.multi
    @api.depends('asset_id','sale_date','unit_price')
    def _compute_gain_loss_accum(self):
        self.amount_gain_loss = round((self.unit_price + self.amount_per_day)-self.asset_id.price_computed,2)

    #fields
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get('fixed.asset'), required=True)
    asset_id = fields.Many2one('account.asset.asset',string="Asset",default = _get_id,required=True,readonly=True)
    partner_id = fields.Many2one("res.partner",string="Customer",required=True)
    unit_price = fields.Float("Price",help="Price for sale")
    sale_date = fields.Date("Sale Date" ,required=True,copy=False, index=True, default=fields.Date.context_today)
    amount_per_day = fields.Float("Depr. Amount",compute ="get_amount_depr_accum")
    remaining_value = fields.Float(string="Next Period Depreciation",compute ="get_amount_depr_accum")
    amount_gain_loss = fields.Float(string="Gain/Loss Amount",compute="_compute_gain_loss_accum")


    @api.multi
    def action_invoice_create(self):

        invoice_obj = self.env['account.invoice']
        invoice_line_obj = self.env['account.invoice.line']
        stock_obj = self.env["stock.picking"]
        partner_obj = self.env["res.partner"]

        res = {}

        if not self.partner_id:
            raise UserError(_('No Partner Defined please specific one'))

        partner = self.partner_id
        account_id = partner.property_account_receivable_id.id
        payment_term_id = partner.property_payment_term_id.id

        res = self.env['res.partner'].address_get(['contact', 'invoice'])
        contact_addr_id = res['contact']
        invoice_addr_id = res['invoice']

        analytic_id=self.asset_id.account_analytic_id and self.asset_id.account_analytic_id.id or False

        comment = _("Sale Asset ") + self.asset_id.name
        journal = self.env['account.journal'].search([('type', '=', 'sale')], limit=1)

        invoice_vals = {
            'origin': self.asset_id.number,
            'type': 'out_invoice',
            'account_id': account_id,
            'partner_id': partner.id,
            'partner_shipping_id': partner.id,
            "date_invoice" : self.sale_date,
            'comment': comment,
            'payment_term_id': payment_term_id,
            'company_id':self.company_id.id,
            "date_due" : self.sale_date,
            "date_posted" : self.sale_date,
            'currency_id': 137,
            'currency_rate': 1,
            'currency_rate_date': False,
            'invoice_line_ids':[],
            'tax_line_ids': [],
            'journal_id': journal.id,
            }
        invoice_id = invoice_obj.create(invoice_vals)
        invoice_line_vals={
                "account_analytic_id":self.asset_id.account_analytic_id.id,
                "account_id": self.asset_id.fixed_asset_account_id.id,
                "analytic_tag_ids": self.asset_id.account_analytic_tag.id,
                "asset_category_id": self.asset_id.category_id.id,
                'discount': 0,
                "invoice_id": invoice_id.id,
                "invoice_line_tax_ids": self.asset_id.tax_id,
                'name':self.asset_id.name,
                'price_unit':self.unit_price,
                'after_global_discount': self.unit_price,
                'quantity': 1,
                'invoice_line_tax_ids': [[6,False,[self.asset_id.tax_id.id]]],
        }
        invoice_line_id = invoice_line_obj.create(invoice_line_vals)
        return invoice_id

    @api.multi
    def check_je_current(self,asset,sale_date):
        asset_month_line_obj = self.env['account.asset.depreciation.line']
        asset_month_line_id = asset_month_line_obj.search(
                                        [ ('asset_id','=',asset.id)
                                        , ('date_from','<=',sale_date)
                                        , ('date_to','>=',sale_date)
                                        , ('compute_type','=','accounting')])
        for asset_month_line in asset_month_line_id:
            month_line = asset_month_line_obj.browse(asset_month_line.id)
            if month_line.move_id:
                if month_line.move_id.state == 'posted':
                    return True
                else:
                    raise UserError(_('You should create depreciation entires'))
            else:
                raise UserError(_('This Assets has been created depreciation entires in current period.\n You cannot sale this assets'))
        return True

    @api.multi
    def check_over_je(self,asset,sale_date):
        asset_month_line_obj = self.env['account.asset.depreciation.line']
        asset_month_line_ids = asset_month_line_obj.search(
                                        [ ('asset_id','=',asset.id)
                                        , ('date_to','>',sale_date)
                                        , ('compute_type','=','accounting')])

        for asset_month_line in asset_month_line_ids:
            asset_month_line_objs = asset_month_line_obj.browse(asset_month_line.id)
            for line_id in asset_month_line_objs:
                if line_id.move_id.state =='posted':
                    #asset.update({'state': 'close'})
                    raise UserError(_('This Assets has been created depreciation entires in previos period.\n You cannot sale this assets'))
        return True

    @api.multi
    def check_over(self,asset,date):
        asset_month_line_obj = self.env['account.asset.depreciation.line']
        asset_month_line_ids = asset_month_line_obj.search(
                                        [ ('asset_id','=',asset.id)
                                        , ('date_to','>',date)
                                        , ('compute_type','=','accounting')])
        if month_line.move_id:
            if month_line.move_id:
                if month_line.move_id.state == 'posted':
                    return True
                else:
                    raise UserError(_('You should create depreciation entires'))
            else:
                raise UserError(_('This Assets has been created depreciation entires in current period.\n You cannot sale this assets'))
        return True

    def get_date_date(self, assets, date):
        asset_month_line_obj = self.env['account.asset.depreciation.line']

        asset_month_line_id = asset_month_line_obj.search(
                                        [ ('asset_id','=',assets.id)
                                        , ('compute_type','=','accounting')
                                        , ('date_from','<=',date)
                                        , ('date_to','>=',date)])

        if not asset_month_line_id:
            date = 0
        else:
            date = 1
        return date

    def get_last_date(self, assets, date):
        sale_date = datetime.strptime(date,"%Y-%m-%d")
        date_from = '%s-%s-0%s'%(sale_date.year,sale_date.month,1)
        asset_month_line_obj = self.env['account.asset.depreciation.line']

        asset_month_line_id = asset_month_line_obj.search(
                                        [ ('asset_id','=',assets.id)
                                        , ('compute_type','=','accounting')
                                        , ('date_from','<',date_from)
                                        , ('move_id','=',False)])

        if  asset_month_line_id:
            date = 0
        else:
            date = 1
        return date

    @api.multi
    def btn_done(self):
        asset_month_line_obj = self.env['account.asset.depreciation.line']
        #date = time.strftime('%Y-%m-%d')

        #get asset obj from wizard
        for wiz in self:

            asset = wiz.asset_id
            date = wiz.sale_date
            sale_date = datetime.strptime(wiz.sale_date,"%Y-%m-%d")
            end_month = calendar.monthrange(sale_date.year,sale_date.month)
            move_id = False
            check_date = wiz.get_date_date(asset,date)
            check_last_date = wiz.get_last_date(asset,date)
            if check_last_date == 0:
                raise UserError(_('You should create depreciation entires last month'))
            if check_date == 1:
                if sale_date.day != end_month[1]: ###not end month 
                    move_id = self.create_account_move(asset,date)
                    je_sale_over_month = self.check_over_je(asset,date)
                else:
                    je_current_month = self.check_je_current(asset,date)
            else:
                je_sale_over_month = self.check_over(asset,asset.date_stop)
                #move_id = self.create_account_move(asset,date)

            invoice_id = self.action_invoice_create()
            invoice_id.compute_taxes(asset)

            # Update move_id to asset
            #if asset.asset_type =="view":
                #for child in asset.child_ids: #Insert Companent
                    #asset_month_line_id = asset_month_line_obj.search(
                                                #[ ('asset_id','=',child.asset_id.id)
                                                #, ('compute_type','=','accounting')
                                                #, ('date_from','<=',date)
                                                #, ('date_to','>=',date)])
                    #if sale_date.day != end_month[1]:
                        #asset_month_line_id.update({'move_id':move_id})
                    #child.update({'out_invoice_id': invoice_id.id,'state': 'close'})
            #else:
            asset_month_line_id = asset_month_line_obj.search(
                                            [ ('asset_id','=',asset.id)
                                            , ('compute_type','=','accounting')
                                            , ('date_from','<=',date)
                                            , ('date_to','>=',date)])

            if sale_date.day != end_month[1]:
                asset_month_line_id.update({'move_id':move_id})
            asset.update({'out_invoice_id': invoice_id.id,'state': 'close'})
        xml_id = "ac_account_thai.action_invoice_out_invoice"
        if xml_id:
            result = self.env.ref(xml_id).read()[0]
            invoice_domain = safe_eval(result['domain'])
            invoice_domain.append(('id', '=', invoice_id.id))
            result['domain'] = invoice_domain
            return result
        return True

        #return {
            #'name': _('customer invoice'),
            #'view_type': 'form',
            #'view_mode': 'tree,form',
            #'res_model': 'account.invoice',
            #'view_id': False,
            #'type': 'ir.actions.act_window',
            #'domain': [('id', '=', invoice_id.id),('type','=','out_invoice')],
        #}

    @api.multi
    def get_amount_depr_accum_2(self, assets, date):
        amount_depr_accum = 0.0
        asset_month_line_obj = self.env['account.asset.depreciation.line']

        asset_month_line_id = asset_month_line_obj.search(
                                        [ ('asset_id','=',assets.id)
                                        , ('compute_type','=','accounting')
                                        , ('date_from','<=',date)
                                        , ('date_to','>=',date)])

        if asset_month_line_id:
            date_start = (datetime.strptime(asset_month_line_id.date_from, "%Y-%m-%d"))
            date_stop = (datetime.strptime(date,"%Y-%m-%d"))
            num_of_day = (date_stop - date_start).days +1
            depr_per_day = asset_month_line_id.amount/asset_month_line_id.num_of_day
            depr = (depr_per_day*num_of_day)
            amount_depr_accum = round(depr,2)

        return amount_depr_accum

    def create_account_move(self,asset,date):
        lines=[]

        # Get current period
        journal_id = asset.company_id.journal_id.id
        ds = datetime.strptime(date, "%Y-%m-%d")
        date_name = ("Depreciation Record %s") % str(ds.month) + '/' + str(ds.year)
        period_id = str(ds.month) + '/' + str(ds.year)
        vals={
            "journal_id": journal_id,
            "period_id": period_id,
            "date": date,
            "line_ids": [],
            "ref": date_name,
            "origin":asset.number,
        }

        #group_cre = {}
        #group_de = {}
        #if asset.asset_type =="view":
            #for child in asset.child_ids: #Insert Companent
                #num_of_day = datetime.strptime(date, "%Y-%m-%d").date().day
                #depr_per_day = child.depr_per_day
                #depr = depr_per_day*num_of_day
                #amt = self.get_amount_depr_accum(child,date)
                #line_vals = {
                    #"analytic_account_id": child.account_analytic_id.id,
                    #"date": date,
                    #"ref":'',
                    #"name": date_name,
                #}
                    ## group data credit
                #account_cre = child.accum_dep_account_id
                #key_cre = account_cre.id
                #cre_vals = line_vals
                #cre_vals.update({
                    #"account_id": key_cre,
                    #"debit": 0.0,
                    #"credit": amt,
                #})
                #if key_cre in group_cre:
                    #group_cre[key_cre]['credit'] += amt
                #else:
                    #group_cre.setdefault(key_cre,{}).update(cre_vals)

                ## group data debit
                #account_de = child.dep_exp_account_id
                #key_de = account_de.id
                #de_vals = line_vals
                #de_vals.update({
                    #"account_id": key_de,
                    #"debit": amt,
                    #"credit": 0.0,
                #})
                #if key_de in group_de:
                    #group_de[key_de]['debit'] += amt
                #else:
                    #group_de.setdefault(key_de,{}).update(de_vals)
            #for g_cre in group_cre.values():
                #vals['line_ids'].append((0, 0, g_cre))
            #for g_de in group_de.values():
                #vals['line_ids'].append((0, 0, g_de))
        #else:
            # Get amount
        #num_of_day = datetime.strptime(date, "%Y-%m-%d").date().day
        #depr_per_day = asset.depr_per_day
        #depr = depr_per_day*num_of_day
        amt = self.get_amount_depr_accum_2(asset,date)
        #amt = self.amount_per_day
        #Debit
        line_vals={
            "account_id": asset.dep_exp_account_id.id,
            "debit": amt,
            "credit": 0.0,
            "analytic_account_id": asset.account_analytic_id.id,
            "date": date,
            "ref":'',
            "name": date_name,
        }
        vals['line_ids'].append((0, 0, line_vals))
        #credit
        line_vals={
            "account_id": asset.accum_dep_account_id.id,
            "debit": 0.0,
            "credit": amt,
            "analytic_account_id": asset.account_analytic_id.id,
            "date": date,
            "ref":'',
            "name": date_name,
        }
        vals['line_ids'].append((0, 0, line_vals))

        move_id=self.env["account.move"].create(vals)
        return move_id

