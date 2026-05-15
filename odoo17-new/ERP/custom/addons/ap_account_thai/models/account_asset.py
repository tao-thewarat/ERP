# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import RedirectWarning, UserError, ValidationError
from dateutil.relativedelta import *
from datetime import *
from odoo.osv import expression
from dateutil.relativedelta import relativedelta
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DF
from odoo.tools import float_compare, float_is_zero
from odoo.addons import decimal_precision as dp

# from datetime import datetime, timedelta
import calendar
import logging
_logger = logging.getLogger(__name__)


class AccountAssetAsset(models.Model):
    _inherit = ['account.asset.asset']
    _order = "id desc"

    _CONTROL_STATE={"draft":[("readonly",False)]}
    _REQUIRED = {'readonly': True, 'states': {'draft': [('readonly', False)]}}
    _OPTIONAL = {'required': False, 'readonly': True, 'states': {'draft': [('readonly', False)]}}
    _OPTIONAL2 = {'required': False, 'readonly': True, 'states': {'draft': [('readonly', False)],'open': [('readonly', False)]}}
    
    tax_amount_net_value = fields.Float(string="Tax Amount Net Value",store=True)

    def _get_price_purchase(self):
        for obj in self:
            price_purchase_component = value_normal = 0.0
            if obj.asset_type == "view":
                asset = obj.env["account.asset.asset"].search([("parent_id","=", obj.id)])
                if asset:
                    for child in asset:
                        if child.asset_type =="component":
                            price_purchase_component += child.value
            elif obj.asset_type !="view":
                value_normal = obj.value


            obj.update({
                        # 'price_purchase':price_purchase_component,
                        # 'value':price_purchase_component,
                        # 'price_computed':price_purchase_component,
                        # 'tax_price_computed':price_purchase_component,
                        'value_normal': value_normal,
                        'value_component': price_purchase_component,
                        'price_purchase_component' : price_purchase_component
            })




    def _get_salvage(self):
        for obj in self:
            if obj.asset_type =="view":
                asset = obj.env["account.asset.asset"].search([("parent_id","=", obj.id)])
                salvage = 0.0
                for child in asset:
                    if child.asset_type =="component":
                        salvage += 1.0#child.salvage_value
                obj.salvage_value = salvage

    def _get_salvage_tax(self):
        for obj in self:
            if obj.asset_type =="view":
                asset = obj.env["account.asset.asset"].search([("parent_id","=", obj.id)])
                salvage = 0.0
                for child in asset:
                    if child.asset_type =="component":
                        salvage += 1.0 #child.salvage_value
                obj.tax_salvage_value = salvage

    def _get_qty(self):
        qty = 0.0
        for obj in self:
            if obj.asset_type =="view":
                asset = obj.env["account.asset.asset"].search([("parent_id","=", obj.id)])
                for child in asset:
                    if child.asset_type =="component":
                        qty +=1.0
                obj.qty += qty
            else:
                obj.qty = 1


    #def _get_price_purchase(self):
        #for obj in self:
            #price_purchase_component = 0.0
            #if obj.asset_type =="view":
                #asset = obj.env["account.asset.asset"].search([("parent_id","=", obj.id)])
                #for child in asset:
                    #if child.asset_type =="normal":
                        #price_purchase_component += child.value
                #obj.write({'price_purchase':price_purchase_component,
                            #'value':price_purchase_component,
                            #'price_computed':price_purchase_component,
                            #'tax_price_computed':price_purchase_component,
                #})
        #return price_purchase_component

    #def _get_salvage(self):
        #for obj in self:
            #if obj.asset_type =="view":
                #asset = obj.env["account.asset.asset"].search([("parent_id","=", obj.id)])
                #salvage = 0.0
                #for child in asset:
                    #if child.asset_type =="normal":
                        #salvage += 1.0#child.salvage_value
                #obj.salvage_value = salvage
            ##else:
                ##obj.salvage_value = 1.0

    #def _get_salvage_tax(self):
        #for obj in self:
            #if obj.asset_type =="view":
                #asset = obj.env["account.asset.asset"].search([("parent_id","=", obj.id)])
                #salvage = 0.0
                #for child in asset:
                    #if child.asset_type =="normal":
                        #salvage += 1.0 #child.salvage_value
                #obj.tax_salvage_value = salvage
            ##else:
                ##obj.tax_salvage_value = 1.0


    #def _get_qty(self):
        #qty = 0.0
        #for obj in self:
            #if obj.asset_type =="view":
                #asset = obj.env["account.asset.asset"].search([("parent_id","=", obj.id)])
                #for child in asset:
                    #if child.asset_type =="normal":
                        #qty +=1.0
                #obj.qty += qty
            #else:
                #obj.qty = 1

    # 
    # @api.depends('price_computed','balance_begin')
    def _get_actual_computed(self):
        for obj in self:
            price_computed = obj.price_computed
            balance_begin = obj.balance_begin
            # actual_computed = price_computed - balance_begin
            actual_computed = price_computed + balance_begin
            obj.actual_computed = actual_computed

    
    @api.depends('tax_price_computed')
    def _get_tax_actual_computed(self):
        for obj in self:
            tax_price_computed = obj.tax_price_computed
            balance_begin = obj.tax_balance_begin
            tax_actual_computed = tax_price_computed - balance_begin
            obj.tax_actual_computed = tax_actual_computed

    
    @api.depends('date_begin','date_actual_start','category_id')
    def _get_date_stop(self):
        for asset in self:
            if asset.date_actual_start:


                ###V13
                d2 = fields.Date.from_string(asset.date_actual_start)
                d1 = fields.Date.from_string(asset.date_begin)
                num_diff = (d2 - d1).days
                
                # diff = datetime.strptime(asset.date_actual_start,'%Y-%m-%d')-datetime.strptime(asset.date_begin,'%Y-%m-%d')
                start = fields.Date.from_string(asset.date_actual_start) #-  diff

                # asset.num_diff = diff.days
                asset.num_diff = num_diff


                # raise UserError(_('days = %d ') % (int(diff.days) ,))



                #num_of_day = asset.duration*365
                # stop = start+relativedelta(days=int(num_of_day) or 0) -  relativedelta(days=1)
                # stop = start+relativedelta(years=int(asset.duration) or 0) - relativedelta(days=int(diff.days)+1)

                stop = start+relativedelta(years=int(asset.duration) or 0) - relativedelta(days=1)


                end_date = stop + timedelta(days=-(asset.num_diff) )


                # stop1 = start+(relativedelta(years=int(asset.duration) or 0) - relativedelta(days=delta.days+1) )

                # stop1 = start+ timedelta(days=delta.days+1)
                dt = end_date.strftime('%Y-%m-%d')
                # dt1 = stop1.strftime('%Y-%m-%d') 

                asset.date_stop=dt
                # raise UserError(_('days = %d ') % (int(diff.days) ,))

                # str= "xxxxxxxxxx"
                _logger.debug('#############################product_line_ids = %s with X =  %s', 'sssssss', 'sssssssssssss',)

                # _logger.debug('#############################days = %d with dt =   %s = ' ,int(diff.days),str,)

                # raise UserError(_('You delta  %d   stop = %s  stop1 = %s   dt=%s   dt1= %s  end_date = %s.') % (delta.days,stop,stop1,dt,dt1,asset.date_stop,))
                # if asset.date_dispose and asset.date_dispose < dt:
                #     asset.date_stop=asset.date_dispose
                # elif asset.date_sold and asset.date_sold < dt:
                #     asset.date_stop=asset.date_sold

    
    @api.depends('date_purchase','category_id')
    def _get_tax_date_stop(self):
        for asset in self:
            if asset.date_purchase:
                # start = datetime.strptime(asset.date_purchase,'%Y-%m-%d')
                start = fields.Date.from_string(asset.date_purchase)
                stop = start+relativedelta(years=asset.tax_duration or 0) -  relativedelta(days=1)
                dt = stop.strftime('%Y-%m-%d')
                asset.tax_date_stop=dt
                if asset.date_dispose and asset.date_dispose < dt:
                    asset.tax_date_stop=asset.date_dispose
                elif asset.date_sold and asset.date_sold < dt:
                    asset.tax_date_stop=asset.date_sold

    def _get_amount(self):
        date_str= datetime.now().strftime("%Y-%m-%d")
        line_obj=self.env["account.asset.depreciation.line"].search([("compute_type","=","accounting")])
        if not date_str:
            date_str=time.strftime("%Y-%m-%d")
        # Get period
        for asset in self:
            for periods in asset.periods:
                if periods.date_from and periods.date_to:
                    # period_start = datetime.strptime(periods.date_from,"%Y-%m-%d")
                    period_start = fields.Date.from_string(periods.date_from)
                    # period_stop = datetime.strptime(periods.date_to,"%Y-%m-%d")
                    period_stop = fields.Date.from_string(periods.date_to)
                else:
     
                    date = fields.Date.from_string(date_str)
                    period_id=asset.env["account.asset.depreciation.line"].search([("date_from","=",date_str),("compute_type","=","accounting")])

                    if period_id:
                        period=asset.env["account.asset.depreciation.line"].browse(period_id[0])
                        period_start = fields.Date.from_string(periods.date_from)
                        period_stop = fields.Date.from_string(periods.date_to)

                    else:
                        #In Case of no period defined or closed
                        date = date.today()
                        period_start = datetime(date.year, date.month, 1)
                        period_stop  = datetime(date.year, date.month, calendar.mdays[date.month])

            depr_start = False
            if asset.date_actual_start:
                depr_start = fields.Date.from_string(asset.date_actual_start)
            #if asset.date_actual_start and asset.balance_begin:
                #depr_start=datetime.strptime(asset.date_actual_start,"%Y-%m-%d")
            depr_per_day=0.0
            amount_compute =  asset.price_computed
            amount_begin = asset.balance_begin
            if asset.price_computed and asset.salvage_value:
                if asset.total_day>0:
                    _year_ = asset.total_day/asset.duration
                    depr_per_day=abs((asset.price_computed-asset.salvage_value) * (asset.dep_rate/100)) /_year_
            depr_stop = False
            if asset.date_stop:
                depr_stop = fields.Date.from_string(asset.date_stop)
                
            date_today = fields.Date.from_string(date_str)
            num_days = 0
            if depr_start:
                num_days=(date_today-depr_start).days+1
            asset.amount_depr = 0.0
            asset.amount_depr_accum = 0.0
            asset.remaining_value = 0.0
            asset.depr_per_day = round(depr_per_day,2)
            asset.num_days = num_days

            if asset.acc_periods:
                line_ids = line_obj.search([('asset_id','=',asset.id),('date_from','<=',date_str),('date_to','>=',date_str),('compute_type','=','accounting')])
                if line_ids:  #### Open
                    for lne in line_ids:
                        asset.amount_depr = lne.amount
                        asset.amount_depr_accum = lne.depreciated_value
                        asset.remaining_value = lne.remaining_value
                else:   #### close asset
                    line_ids = line_obj.search([('asset_id','=',asset.id),('date_from','<=',date_str),('compute_type','=','accounting')])
                    for lne in line_ids:
                        date_to = datetime.strptime(date_str,"%Y-%m-%d")
                        date_line = fields.Date.from_string(lne.date_to)
                        if date_to.year == date_line.year and date_to.month == date_line.month:
                            asset.amount_depr = lne.amount
                            asset.amount_depr_accum = lne.depreciated_value
                            asset.remaining_value = lne.remaining_value
                        else:
                            asset.amount_depr = 0.0
                            asset.amount_depr_accum = lne.depreciated_value
                            asset.remaining_value = lne.remaining_value
            else:
                if asset.price_computed and (asset.salvage_value == 0 or not asset.salvage_value):  #### mode u
                    asset.remaining_value = asset.value
                elif not asset.price_computed and (asset.salvage_value == 0 or not asset.salvage_value): #### mode L
                    continue
                if type(asset.date_purchase) != str or type(asset.date_stop) != str:
                    continue
                if asset.date_purchase > asset.date_stop and asset.salvage_value == 1:
                    asset.amount_depr = 0.0
                    asset.amount_depr_accum = asset.balance_begin
                    asset.remaining_value = asset.salvage_value
            #return vals

    def _get_amount_tax(self):
        date_str= datetime.now().strftime("%Y-%m-%d")
        line_obj=self.env["account.asset.depreciation.line"].search([("compute_type","=","tax")])
        if not date_str:
            date_str=time.strftime("%Y-%m-%d")
        vals={}
        # Get period
        for asset in self:
            for periods in asset.periods:
                if periods.date_from and periods.date_to:
                    # period_start = datetime.strptime(periods.date_from,"%Y-%m-%d")
                    # period_stop = datetime.strptime(periods.date_to,"%Y-%m-%d")
                    period_start = fields.Date.from_string(periods.date_from)
                    period_stop = fields.Date.from_string(periods.date_to)
                else:
                    date = fields.Date.from_string(date_str)
                    period_id=asset.env["account.asset.depreciation.line"].search([("date_from","=",date_str),("compute_type","=","tax")])
                    #period_id=asset.pool.get("account.period").find(cr,uid,date_str,context={'exception':False})

                    if period_id:
                        period=asset.env["account.asset.depreciation.line"].browse(period_id[0])
                        period_start = fields.Date.from_string(asset.date_tax_actual_start)
                        period_stop = fields.Date.from_string(asset.tax_date_stop)
                    else:
                        #In Case of no period defined or closed
                        date = date.today()
                        period_start = datetime(date.year, date.month, 1)
                        period_stop  = datetime(date.year, date.month, calendar.mdays[date.month])

            depr_start = False
            if asset.date_tax_actual_start:
                depr_start = fields.Date.from_string(asset.date_tax_actual_start)

            depr_per_day=0.0
            amount_compute =  asset.tax_price_computed
            amount_begin = asset.tax_balance_begin
            if asset.tax_price_computed and asset.tax_salvage_value:
                if asset.tax_total_day>0:
                    depr_per_day=abs((asset.tax_price_computed-asset.tax_salvage_value) * (asset.tax_dep_rate/100)) / 365
            depr_stop = False
            if asset.tax_date_stop:
                depr_stop = fields.Date.from_string(asset.tax_date_stop)

                
            date_today = (fields.Date.from_string(date_str))
            num_days = 0
            if depr_start:
                num_days=(date_today-depr_start).days+1
            asset.tax_amount_depr = 0.0
            asset.tax_amount_depr_accum = 0.0
            asset.tax_amount_net_value = 0.0
            asset.tax_depr_per_day = round(depr_per_day,2)
            asset.tax_num_days = num_days


            asset.tax_amount_depr = asset.tax_amount_depr_accum = asset.tax_amount_net_value  = asset.tax_remaining_value = 0

            if asset.acc_periods:
                line_ids = line_obj.search([('asset_id','=',asset.id),('date_from','<=',date_str),('date_to','>=',date_str),('compute_type','=','tax')])
                if line_ids:  #### Open
                    for lne in line_ids:
                        asset.tax_amount_depr = lne.amount
                        asset.tax_amount_depr_accum = lne.depreciated_value
                        asset.tax_amount_net_value = lne.remaining_value
                else:   #### close asset
                    
                    line_ids = line_obj.search([('asset_id','=',asset.id),('date_from','<=',date_str),('compute_type','=','tax')])
                    if line_ids: 
                        for lne in line_ids:
                            date_to = fields.Date.from_string(date_str)
                            date_line = fields.Date.from_string(lne.date_to)
                            
                            if date_to.year == date_line.year and date_to.month == date_line.month:
                                asset.tax_amount_depr = lne.amount
                                asset.tax_amount_depr_accum = lne.depreciated_value
                                asset.tax_remaining_value = lne.remaining_value or 0.0
                            else:
                                asset.tax_amount_depr = 0.0
                                asset.tax_amount_depr_accum = lne.depreciated_value
                                asset.tax_remaining_value = lne.remaining_value or 0.0
            else:
                if asset.tax_price_computed and (asset.tax_salvage_value == 0 or not asset.tax_salvage_value):  #### mode u
                    asset.tax_amount_net_value = asset.tax_price_computed
                elif not asset.tax_price_computed and (asset.tax_salvage_value == 0 or not asset.tax_salvage_value): #### mode L
                    continue
                if asset.date_purchase > asset.tax_date_stop and asset.tax_salvage_value == 1:
                    asset.tax_amount_depr = 0.0
                    asset.tax_amount_depr_accum = asset.tax_balance_begin
                    asset.tax_amount_net_value = asset.tax_salvage_value
            #return vals 

    def _get_total_day(self):
        for obj in self:
            obj.total_day = 0.0
            if obj.asset_type != 'view':
                obj.total_day = sum(line.num_of_day for line in obj.acc_periods)

    def _get_total_day_tax(self):
        for obj in self:
            obj.tax_total_day = 0
            if obj.asset_type != 'view':
                obj.tax_total_day = sum(line.num_of_day for line in obj.tax_periods)

    
    def get_amount_depr_accum_2(self, assets):
        asset_month_line_obj = self.env['account.asset.depreciation.line']

        asset_month_line_id = asset_month_line_obj.search(
                                        [ ('asset_id','=',assets.id)
                                        , ('compute_type','=','accounting')
                                        , ('date_from','<=',assets.date_dispose)

                                        , ('date_to','>=',assets.date_dispose)])
        # if asset_month_line_id:
        #     depr_per_day = asset_month_line_id.amount/asset_month_line_id.num_of_day
        # else:
        #     depr_per_day = assets.depr_per_day


        # date_start = (datetime.strptime(assets.date_actual_start, "%Y-%m-%d"))
        # date_stop = (datetime.strptime(assets.date_dispose,"%Y-%m-%d"))

        # num_of_day = (date_stop - date_start).days +1
        # num_of_day = (date_stop - date_start).days 
        # depr = (depr_per_day*num_of_day) + assets.balance_begin
        # amount_depr_accum = round(depr,2)

        amount_depr_accum = 0



        if asset_month_line_id:
            date_stop = fields.Date.from_string(assets.date_dispose)
            date_start = fields.Date.from_string(asset_month_line_id.date_from)

            num_of_day = (date_stop - date_start).days 
            depr = asset_month_line_id[-1].depreciated_value -  asset_month_line_id[-1].amount
            depr2 = asset_month_line_id[-1].amount_per_day * num_of_day
            amount_depr_accum = round(depr + depr2 ,2)
            # amount_depr_accum = round(assets.price_computed - amount_depr_accum,2)
        return amount_depr_accum


    def _compute_gain_loss_accum(self):
        for asset in self:
            invoice = asset.out_invoice_id
            # if asset.state=="close":
            #     if invoice:
            #         sale_amt = invoice.amount_untaxed
            #         amount_depr_accum = asset.get_amount_depr_accum(asset,invoice)
            #         amount_purchase = asset.value
            #         net_amt =  round(sale_amt + amount_depr_accum,2)
            #         profit_amt = round(net_amt - amount_purchase,2)
            #         asset.depreciated_value = amount_depr_accum
            #         asset.amount_gain_loss = profit_amt
            # elif asset.state=="dispose":
            #     amount_depr_accum = self.get_amount_depr_accum_2(asset)
            #     amount_purchase = asset.value
            #     amount_dispose =  round(amount_depr_accum - amount_purchase,2)
            #     asset.depreciated_value = amount_depr_accum
            #     asset.amount_gain_loss = amount_dispose
            asset.depreciated_value = 0
            asset.amount_gain_loss = 0

    @api.model
    def _default_required_type(self):
        required_type = self._context.get('default_type', False)
        return required_type


    def _get_total_day_tax(self):
        for obj in self:
            obj.tax_total_day = 0.0
            if obj.asset_type != 'view':
                obj.tax_total_day = sum(line.num_of_day for line in obj.tax_periods)


    # @api.depends('duration','num_diff','total_day')
    # def _get_actual_computed(self):
    #     period_year_ratio = 0
    #     for obj in self:
    #         period_year_ratio = (1-num_diff/(total_day if obj.total_day > 0 else 1 )) * duration

    #         price_year  = obj.price_computed / period_year_ratio




    # period_year_ratio = fields.Float("Year ratio",compute="_get_ratio")











    #REQUIRED = {'required': True,'asset_type': {'view': [('required', False)]},'states': {'draft': [('readonly', False)]}}
    #field
    #name = fields.Char("Item Name", **_REQUIRED)
    invoice_id = fields.Many2one("account.move",string="Invoice",ondelete="cascade",index=True)
    date_invoice = fields.Date(related='invoice_id.invoice_date', string='Date Invoice') 
    inv_number = fields.Char(related='invoice_id.name', readonly=True)
    invoice_number = fields.Char("Invoice No.", copy=False)

    purchase_id = fields.Many2one("purchase.order",string="Puchase")
    purchase_number = fields.Char("Purchase No.", copy=False)

    number = fields.Char("Asset Number", copy=False,default='/',index=True,**_REQUIRED)
    fixed_asset_account_id = fields.Many2one("account.account", "Fixed Asset Account",domain=[('deprecated', '=', False)],index=True, **_REQUIRED)
    #asset_type = fields.Selection([("view", "View"), ("normal", "Normal"), ], "Asset Type",default ="normal",**_REQUIRED)
    asset_type = fields.Selection([("view", "View"), ("normal", "Normal"),("component", "Components"), ], "Asset Type",default ="normal",**_REQUIRED)
    date_purchase = fields.Date('Purchase Date', copy=False, index=True, default=fields.Date.context_today, **_REQUIRED)
    date_begin = fields.Date('Begining Date', copy=False, index=True, default=fields.Date.context_today, **_REQUIRED)
    date_actual_start = fields.Date("Openning Date",index=True,default=fields.Date.context_today, **_REQUIRED , copy=False)

    

    date_dispose = fields.Date("Dispose Date",index=True, **_OPTIONAL)
    move_id_dispose = fields.Many2one("account.move", "Dispose Journal Entry", on_delete="cascade",index=True,)
    date_sold = fields.Date("Sold Date",index=True,**_OPTIONAL)
    account_analytic_id = fields.Many2one('account.analytic.account',index=True, string='Analytic Account',**_OPTIONAL)
    # account_analytic_tag = fields.Many2many('account.analytic.tag',index=True, string='Analytic Tags')

    account_analytic_tag = fields.Many2many('account.analytic.tag', 'account_move_analytic_rel', 'move_id', 'analytic_id', 'Analytic')

    price_purchase = fields.Float("Purchase Price", **_REQUIRED)
    price_purchase_component = fields.Float("Purchase Price",compute=_get_price_purchase)
    value_component = fields.Float("Gross Value View",store=True,compute=_get_price_purchase)
    value_normal = fields.Float("Gross Value",store=True,compute=_get_price_purchase)
    description = fields.Text("Description",**_OPTIONAL)
    dep_rate = fields.Float("Depreciation Rate (%)",index=True,related='category_id.dep_rate', **_REQUIRED)
    #dep_method = fields.Selection([("line", "Straight Line"), ("decline", "Declining Balance")], "Depreciation Method", **_REQUIRED)
    accum_dep_account_id = fields.Many2one("account.account", "Depreciation Entries: Asset Account",domain=[('deprecated', '=', False)],index=True, **_OPTIONAL)
    dep_exp_account_id = fields.Many2one("account.account", "Depreciation Entries: Expense Account",domain=[('deprecated', '=', False)],index=True, **_OPTIONAL)
    state = fields.Selection([('draft', 'Pending'), ('open', 'Registered'), ('close', 'Sold'),('dispose', 'Dispose'),('cancel', 'Cancel')], 'Status', copy=False, default='draft',index=True,
        help="When an asset is created, the status is 'Draft'.\n"
            "If the asset is confirmed, the status goes in 'Running' and the depreciation lines can be posted in the accounting.\n"
            "You can manually close an asset when the depreciation is over. If the last line of depreciation is posted, the asset automatically goes in that status.")

    book_val = fields.Float("Book Value", readonly=True)
    accum_dep_val = fields.Float("Accum. Depr. Value", readonly=True)
    last_dep = fields.Date("Last depreciation", readonly=True)
    # for multi-company
    # company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env.user.company_id,index=True, **_REQUIRED)
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env.company,index=True, **_REQUIRED)
    periods = fields.One2many("account.asset.depreciation.line", "asset_id", "Periods")
    acc_periods = fields.One2many("account.asset.depreciation.line", "asset_id", "Depreciation Periods", domain=[("compute_type","=","accounting")],readonly = True)
    tax_periods = fields.One2many("account.asset.depreciation.line", "asset_id", "Tax Depreciation Periods", domain=[("compute_type","=","tax")],readonly= True)

    date_stop = fields.Date("End Date",compute="_get_date_stop",index=True, store=True,**_OPTIONAL)
    date_stop_actual = fields.Date("End Date",index=True,**_OPTIONAL)

    duration = fields.Integer("Duration (Year)",related='category_id.duration', **_REQUIRED)
    

    tax_date_stop = fields.Date("Tax End Date" ,compute ="_get_tax_date_stop",index=True, store=True,**_OPTIONAL)
    tax_duration = fields.Integer("Tax Duration (Year)",related='category_id.tax_duration',**_OPTIONAL)
    tax_dep_rate = fields.Float("Tax Depreciation Rate (%)",related='category_id.tax_dep_rate',**_OPTIONAL)
    tax_method = fields.Selection([('linear', 'Linear'), ('degressive', 'Degressive')], string='Tax Computation Method', required=True, states={'draft': [('readonly', False)]},index=True, default='linear',)

    tax_book_val = fields.Float("Tax Book Value", compute="_get_tax_book_val", store=True)
    tax_last_dep = fields.Date("Tax Last depreciation", compute="_get_tax_book_val", store=True)
    tax_accum_dep_val = fields.Float("Tax Accum. Depr. Value", compute="_get_tax_book_val", store=True)
    location_id = fields.Many2one("stock.location", "Location",index=True,**_OPTIONAL2)
    department_id = fields.Many2one("hr.department", "Department",index=True,related= False,**_OPTIONAL2)
    employee_id = fields.Many2one("hr.employee", "Responsible",index=True, **_OPTIONAL)
    branch_id = fields.Many2one('res.branch',  string="Branch")
    project_id = fields.Many2one('project.project', string='Project')
    parent_id = fields.Many2one("account.asset.asset", "Parent",index=True, domain=[("asset_type","=",'view')],**_OPTIONAL)

    child_ids = fields.One2many("account.asset.asset", "parent_id", "Related Asset",**_OPTIONAL)
    serial_number= fields.Char("Serial Number",**_OPTIONAL)
    origin = fields.Char("Origin",**_OPTIONAL)
    reference = fields.Char("Reference",**_OPTIONAL)


    responsible_name= fields.Char("Responsible name",**_OPTIONAL)
    location_name= fields.Char("Location name",**_OPTIONAL)



    price_computed = fields.Float("Computed Price", **_REQUIRED)
    balance_begin = fields.Float("Beginning Accum Depr", **_OPTIONAL)
    actual_computed = fields.Float("Actual Computed", compute="_get_actual_computed",  store=True)
    
    qty = fields.Float("Qty",default=1.0, compute ="_get_qty",**_OPTIONAL)

    date_tax_actual_start = fields.Date("Tax Start Date",index=True,default=fields.Date.context_today,**_REQUIRED)
    tax_price_computed = fields.Float("Tax Computed Price",**_OPTIONAL )
    tax_balance_begin = fields.Float("Tax Beginning Accum Depr",**_OPTIONAL)
    tax_actual_computed = fields.Float("Tax Actual Computed", compute="_get_tax_actual_computed", function_multi=True, store=True,**_OPTIONAL)

    value = fields.Float(string='Gross Value', readonly=True, digits=0, states={'draft': [('readonly', False)]}, oldname='purchase_value')

    amount_depr = fields.Float(compute="_get_amount",string="Current Depreciation")
    amount_depr_accum = fields.Float(compute="_get_amount",string="Cumulative Depreciation")
    remaining_value = fields.Float(compute="_get_amount",string="Next Period Depreciation")
    total_day = fields.Integer(compute="_get_total_day",string="Total Day",)
    depr_per_day = fields.Float(compute="_get_amount",string="Depr/Day",)
    num_days = fields.Integer(compute="_get_amount",string="Compute Days")
    num_diff = fields.Integer(string="Diff Days" , **_OPTIONAL)


    tax_amount_depr = fields.Float(compute="_get_amount_tax",string="Current Depreciation")
    tax_amount_depr_accum = fields.Float(compute="_get_amount_tax",string="Cumulative Depreciation")
    tax_remaining_value = fields.Float(compute="_get_amount_tax",string="Next Period Depreciation")
    tax_total_day = fields.Integer(compute="_get_total_day_tax",string="Total Day",)
    tax_depr_per_day = fields.Float(compute="_get_amount_tax",string="Depr/Day",)
    tax_num_days = fields.Integer(compute="_get_amount_tax",string="Compute Days")

    account_profit_id = fields.Many2one("account.account","Gain from Asset Account",domain=[('deprecated', '=', False)], index=True,**_REQUIRED)
    account_loss_id = fields.Many2one("account.account","Loss from Asset Account",domain=[('deprecated', '=', False)], index=True, **_REQUIRED)
    tax_id = fields.Many2one("account.tax","Output Vat", index=True, **_REQUIRED)

    out_invoice_id = fields.Many2one("account.move", "Sale Invoice",index=True,)
    ref_sale = fields.Char(related = "name",string="Sale Ref")
    date_sale = fields.Date(related = "out_invoice_id.invoice_date",index=True, string='Sale Date')
    customer_id =fields.Many2one(related = "out_invoice_id.partner_id", relation="res.partner", string="Customer", domain=[('customer','=','1')],index=True)
    amount_sale = fields.Monetary(related = "out_invoice_id.amount_untaxed", string="Sale Amount")
    sell_component = fields.Boolean('Sell')
    salvage_value = fields.Float(string='Salvage Value',compute="_get_salvage",default=1.0, digits=0, store=True,readonly=True, states={'draft': [('readonly', False)]},help="It is the amount you plan to have that you cannot depreciate.")
    tax_salvage_value = fields.Float(string='Tax Salvage Value',compute="_get_salvage_tax",default=1.0, digits=0,store=True, readonly=True, states={'draft': [('readonly', False)]},help="It is the amount you plan to have that you cannot depreciate.")

    amount_gain_loss = fields.Float(string="Gain/Loss Amount",compute="_compute_gain_loss_accum")
    depreciated_value = fields.Float(string="Cumulative Depreciation",compute="_compute_gain_loss_accum")
    required_type = fields.Selection([('sale', 'Sale: Revenue Recognition'), ('purchase', 'Purchase: Asset')],default=_default_required_type,index=True,)

    # voucher_id = fields.Many2one("account.voucher","Purchase Receipts",states={'draft': [('readonly', False)]}, copy=False)
    move_id = fields.Many2one("account.move","Journal Entries",states={'draft': [('readonly', False)]}, copy=False)



    def action_compute_asset(self):
        for x in self:
            x.button_compute()


    @api.constrains( 'code','date_begin', 'date_actual_start')
    def _check_action_date(self):
        for asset in self:
            if asset.code:
                if self.search_count([('code', '=', asset.code)]) > 1:
                    raise ValidationError(_(
                        'รหัส (%s) ซ้ำ') % asset.code) 

            if asset.date_begin and asset.date_actual_start and asset.date_actual_start < asset.date_begin:
                raise ValidationError(_('์Openning date cannot be set before Begining date.') + "\n" +
                                      _("์Openning '%s' Begining '%s' ") % (asset.date_actual_start, asset.date_begin)
                    )


    @api.onchange('invoice_id','purchase_id')
    def onchange_invpo_id(self):
        iv = self.invoice_id.number if self.invoice_id else False
        po = self.purchase_id.name if not self.purchase_id else False
        self.update({
            "purchase_number": po,
            "invoice_number": iv,
        })
        

    @api.onchange('category_id')
    def onchange_categ(self):
        if not self.category_id:
            return {}
        if self.category_id.dep_rate !=0 and self.category_id.tax_dep_rate != 0:
            self.update({
                "fixed_asset_account_id": self.category_id.account_asset_id.id,
                "dep_rate": self.category_id.dep_rate,
                "method": self.category_id.method,
                "tax_dep_rate": self.category_id.tax_dep_rate,
                "tax_method": self.category_id.tax_method,
                "accum_dep_account_id": self.category_id.account_depreciation_id.id,
                "dep_exp_account_id": self.category_id.account_depreciation_expense_id.id,
                "duration": int(100 / self.category_id.dep_rate),
                "tax_duration": int(100 / self.category_id.tax_dep_rate),
                #"salvage_value": 1.0,# self.category_id.salvage_rate,
                "account_profit_id": self.category_id.account_profit_id,
                "account_loss_id": self.category_id.account_loss_id,
                "tax_id": self.category_id.tax_id,
                #"number": self._set_sequence(),
            })
        else:
            self.update({
                "fixed_asset_account_id": self.category_id.account_asset_id.id,
                "dep_rate": self.category_id.dep_rate,
                "method": self.category_id.method,
                "tax_dep_rate": self.category_id.tax_dep_rate,
                "tax_method": self.category_id.tax_method,
                "accum_dep_account_id": self.category_id.account_depreciation_id.id,
                "dep_exp_account_id": self.category_id.account_depreciation_expense_id.id,
                #"salvage_value": 1.0,#self.category_id.salvage_rate,
                "account_profit_id": self.category_id.account_profit_id,
                "account_loss_id": self.category_id.account_loss_id,
                "tax_id": self.category_id.tax_id,
            })

    @api.onchange('value')
    def onchange_price_purchase(self):
        if not self.value:
            return {}
        if self.category_id:
            self.update({
                "price_purchase": self.value,
                "price_computed": self.value,
                "tax_price_computed": self.value,
                "salvage_value": self.salvage_value,
            })

    @api.onchange('parent_id')
    def onchange_parent_id(self):
        if not self.parent_id:
            return {}
        self.update({
            "date_purchase": self.parent_id.date_purchase,
            "date_actual_start": self.parent_id.date_actual_start,
            "serial_number": self.parent_id.serial_number,
        })

    @api.onchange('duration')
    def onchange_duration(self):
        if not self.duration:
            return {}
            
        self.update({
            "dep_rate": (100 / self.duration),
        })

    @api.onchange('dep_rate')
    def onchange_dep_rate(self):
        if not self.dep_rate:
            return {}
        self.update({
            "duration": (100 / self.dep_rate),
        })


    # @api.onchange('duration')
    # def onchange_duration(self):

    #     res = super(AccountAssetAsset,self).onchange_duration()
    #     period_year_ratio = (1-self.num_diff/(self.total_day if obj.total_day > 0 else 1 )) * self.duration
    #     self.update({
    #         "dep_rate2": (100 / period_year_ratio),
    #     })


    
    def create_move(self, post_move=True):
        res = super(AccountAssetAsset,self).create_move()
        end_of_month =  str(fields.Date.from_string(self.date_to) + relativedelta(months=+1, day=1, days=-1))[:10]
        res['date'] = end_of_month
        return res




    @api.model
    def _cron_generate_entries(self):
        self.compute_generated_entries(datetime.today())



    @api.model
    def compute_generated_entries(self, date, categ_ids=None, asset_type=None):
        # Entries generated : one by grouped category and one by asset from ungrouped category
        created_move_ids = []
        asset_type=None
        type_domain = []
        categ_domain = []
        if asset_type:
            type_domain = categ_domain = [('type', '=', asset_type)]
        if categ_ids:
            if len(categ_ids) == 1:
                type_domain += [('category_id', '=', categ_ids[0].id)]
                categ_domain += [('id', '=', categ_ids[0].id)]
            else:
                type_domain += [('category_id', 'in', categ_ids.ids)]
                categ_domain += [('id', 'in', categ_ids.ids)]

        ungrouped_assets = self.env['account.asset.asset'].search(type_domain + [('state', '=', 'open'), ('category_id.group_entries', '=', False)])
        created_move_ids += ungrouped_assets._compute_entries(date, group_entries=False)

        for grouped_category in self.env['account.asset.category'].search(categ_domain + [('group_entries', '=', True)]):
            assets = self.env['account.asset.asset'].search([('state', '=', 'open'), ('category_id', '=', grouped_category.id)])
            created_move_ids += assets._compute_entries(date, group_entries=True)
        return created_move_ids

    
    def _compute_entriesXXXXXXX(self, date , group_entries=False):
        # depreciation_ids = self.env['account.asset.depreciation.line'].search([('asset_id', 'in', self.ids),('date_from','<=',date),('date_to','>=',date),('move_check', '=', False)], limit=1)
        depreciation_ids = self.env['account.asset.depreciation.line'].search([('asset_id', 'in', self.ids),('date_from','<=',date),('date_to','>=',date),('move_check', '=', False)])
    #     if group_entries:
    #         return depreciation_ids.create_grouped_move()
    #     return depreciation_ids.create_move()
        # raise UserError(_('Sequence Code : %s') % (depreciation_ids,))
        for asset_line in depreciation_ids:
            asset_line.create_move(True)


        return 


    # kitcle 2565 ยกมาจาก om_account_asset
    # def _compute_entries(self, date, group_entries=False):
    #     depreciation_ids = self.env['account.asset.depreciation.line'].search([
    #         ('asset_id', 'in', self.ids), ('depreciation_date', '<=', date),
    #         ('move_check', '=', False)])
    #     if group_entries:
    #         return depreciation_ids.create_grouped_move()
    #     return depreciation_ids.create_move()




    @api.onchange('tax_duration')
    def onchange_tax_duration(self):
        if not self.tax_duration:
            return {}
        self.update({
            "tax_dep_rate": (100 / self.tax_duration),
        })

    @api.onchange('tax_dep_rate')
    def onchange_tax_dep_rate(self, context={}):
        if not self.tax_dep_rate:
            return {}
        self.update({
            "tax_duration": (100 / self.tax_dep_rate),
        })

    @api.onchange('date_purchase')
    def onchange_date_purchase(self):
        if not self.date_purchase:
            return {}
        self.update({
            "date_begin": self.date_purchase,
            "date_actual_start": self.date_purchase,
            "date_tax_actual_start": self.date_purchase,
        })


    @api.onchange('value','balance_begin')
    def onchange_balance_begin(self):
        if not self.value:
            return {}
        if not self.balance_begin:
            return {}
        self.update({
            "price_computed": self.value - self.balance_begin ,
        })



    
    def do_register(self):
        for obj in self:
            if obj.state != "draft":
                raise UserError(_("Invalid state"))
            obj.write({"state": "open"})
            # # # # # # # # obj._set_sequence('/')
            if obj.child_ids:
                continue
            if obj.asset_type !='view':
                obj.compute_depr()
                # obj.compute_tax_depr()
                obj.compute()
        return True

    
    def button_compute(self):
        self.compute_depr()

        # self.acc_periods[-1].update({'salvage_value': })



        self.compute()
        return True

    
    def button_cancel(self):
        if self.entry_count != 0:
            raise UserError(_("Can not cancel entry "))

        self.update({'state':'cancel'})
        return True

    
    def button_compute_tax(self):
        self.compute_tax_depr()
        self.compute()
        return True

    def compute_depr(self):
         

        compute_type = 'accounting'
        depreciated_value = 0.0 
        #context.update({'compute_type':compute_type})
        #self.periods.update({'compute_type':compute_type})
        for obj in self:

            #if obj.state != "registered":
                #raise Exception("Can not depreciate fixed asset %s (invalid status)" % obj.number)

            if obj.child_ids:
                # raise UserError(_("xxxxxx   %s") % obj.child_ids)  
                continue
            
            self.remove_period(compute_type)


            #price_purchase = obj.price_purchase
            price_purchase = obj.actual_computed
            price_purchase = obj.balance_begin  +  obj.price_computed


            ds = fields.Date.from_string(obj.date_actual_start,)
            compute_end = fields.Date.from_string(obj.date_stop,)
            # raise UserError(_("xxxxxx   %s") % compute_end)  

            depreciated_value = obj.balance_begin
            # depreciated_value = 0.0
            sequence = 0
            while ds <= compute_end :
                raise UserError(_("xxxxxx   %s") % compute_end)
                
                sequence += 1
                de = self._next_date_stop(ds)
                if de > compute_end:
                    de = compute_end
                num_days = (de - ds).days + 1

                amt, rate,price, rate2 = obj.get_amount(ds.strftime("%Y-%m-%d"), de.strftime("%Y-%m-%d"), compute_type)
                amt = min(amt, price_purchase - (obj.salvage_value or 0))

                #if de == compute_end:
                    #amt = price_purchase - (obj.salvage_value or 0)

                if amt <= 0:
                    break

                #amt = round(amt,2)

                ######### HEADER ^
                # STATEMENT HERE
                depreciated_value += amt or 0.0
                # amount_purchase = obj.price_computed  or 0.0

                amount_purchase = obj.balance_begin + obj.price_computed  - obj.salvage_value  or 0.0
                name = str(ds.month) + '/' + str(ds.year)


                
                vals = {
                    "compute_type": compute_type,
                    "name": name,
                    "asset_id": obj.id,
                    "date_from": ds.strftime("%Y-%m-%d"),
                    "date_to": de.strftime("%Y-%m-%d"),
                    "amount": amt,
                    "amount2": price or 0.0,
                    "amount_per_day": rate,
                    "amount_per_day2": rate2,

                    "num_of_day": num_days,
                    "depreciated_value": depreciated_value  ,
                    "remaining_value": amount_purchase-depreciated_value, 
                    
                    "sequence":sequence,
                }
                # raise UserError(_("xxxxxx   %s") % vals)  

                if str(de.month) + '/' + str(de.year)  ==  str(compute_end.month) + '/' + str(compute_end.year) :
                    vals['amount'] = amt +  amount_purchase-depreciated_value                                                   #                amt + (amount_purchase-depreciated_value - obj.salvage_value)
                    vals['remaining_value'] = obj.salvage_value
                    obj.date_stop_actual = de.strftime("%Y-%m-%d")
            
                if amount_purchase-depreciated_value < 0:

                    vals['remaining_value'] = obj.salvage_value
                    vals['amount'] = amt +  amount_purchase-depreciated_value
                    obj.date_stop_actual = de.strftime("%Y-%m-%d")

                    vals['depreciated_value'] = depreciated_value +  (amount_purchase-depreciated_value)
                    obj.env["account.asset.depreciation.line"].create(vals)

                    break
    
     

                obj.env["account.asset.depreciation.line"].create(vals)
                

                ######### FOOTER v
                # next month

                price_purchase -= amt
                if price_purchase < 0.0001:
                    price_purchase = 1
                ds = self._next_date_start(de)

        return True





    
    def compute_depreciation_board(self):
        if self.asset_type !="view" and self.type !='purchase':
            res = super(AccountAssetAsset, self).compute_depreciation_board()
        return True














    
    def compute_tax_depr(self):
        compute_type = 'tax'
        depreciated_value = 0.0
        #self.periods.update({'compute_type':compute_type})
        for obj in self:

            #if obj.state != "registered":
                #raise Exception("Can not depreciate fixed asset %s (invalid status)" % obj.number)

            if obj.child_ids:
                continue

            obj.remove_period(compute_type)
            if not obj.tax_dep_rate:
                continue

            #price_purchase = obj.price_purchase
            price_purchase = obj.tax_actual_computed

            ds = fields.Date.from_string(obj.date_tax_actual_start,)
            compute_end = fields.Date.from_string(obj.tax_date_stop)
            depreciated_value = obj.tax_balance_begin
            sequence = 0
            while ds <= compute_end:
                sequence += 1
                de = self._next_date_stop(ds)
                if de > compute_end:
                    de = compute_end
                num_days = (de - ds).days + 1

                # amt, rate = obj.get_amount(ds.strftime("%Y-%m-%d"), de.strftime("%Y-%m-%d"), compute_type)
                amt, rate,price, rate2 = obj.get_amount(ds.strftime("%Y-%m-%d"), de.strftime("%Y-%m-%d"), compute_type)
                # amt = min(amt, price_purchase - (obj.tax_salvage_value or 0))

                #if de == compute_end:
                    #amt = price_purchase - (obj.tax_salvage_value or 0)
                if amt <= 0:
                    break

                #amt = round(amt,2)

                ######### HEADER ^
                # STATEMENT HERE
                depreciated_value += amt or 0.0
                amount_purchase = obj.tax_price_computed or 0.0
                name = str(ds.month) + '/' + str(ds.year)
                vals = {
                    "compute_type": compute_type,
                    "name": name,
                    "asset_id": obj.id,
                    "date_from": ds.strftime("%Y-%m-%d"),
                    "date_to": de.strftime("%Y-%m-%d"),
                    "amount": amt,
                    "amount_per_day": rate,
                    "num_of_day": num_days,
                    "depreciated_value": depreciated_value,
                    "remaining_value": amount_purchase-depreciated_value,
                    "sequence" : sequence,
                }
                obj.env["account.asset.depreciation.line"].create(vals)

                ######### FOOTER v
                # next month

                price_purchase -= amt
                ds = self._next_date_start(de)
        return True

    
    def compute(self):
        for obj in self:
            book_vals = obj._get_book_val()
            tax_book_vals = obj._get_tax_book_val()

            accum_dep_val = book_vals[obj.id]["accum_dep_val"]
            book_val = book_vals[obj.id]["book_val"]
            last_dep = book_vals[obj.id]["last_dep"]

            tax_accum_dep_val = tax_book_vals[obj.id]["tax_accum_dep_val"]
            tax_book_val = tax_book_vals[obj.id]["tax_book_val"]
            tax_last_dep = tax_book_vals[obj.id]["tax_last_dep"]

            vals={"accum_dep_val": accum_dep_val
                , "book_val": book_val
                , "last_dep": last_dep
                , "tax_accum_dep_val": tax_accum_dep_val
                , "tax_book_val": tax_book_val
                , "tax_last_dep": tax_last_dep
            
            }
            obj.write(vals)

        return True

    
    def _get_book_val(self):
        vals = {}
        #date = context.get("date")
        last_dep = None
        for obj in self:
            total_dep = 0
            balance_begin = obj.balance_begin or 0

            for period in obj.acc_periods:
                #if not period.asset_move_id:
                    #continue
                #if period.compute_type!='accounting':
                    #continue
                #if obj.date and period.date_to > obj.date:
                    #continue
                total_dep += period.amount
                if period.asset_move_id:
                    last_dep = period.date_to
            book_val = obj.value- (balance_begin + total_dep)

            if obj.state == "close":
                book_val = 0

            vals[obj.id] = {
                "accum_dep_val": balance_begin + total_dep,
                "book_val": book_val,
                "last_dep": last_dep,
            }
        return vals

    
    def _get_tax_book_val(self):
        vals = {}
        for obj in self:
            total_dep = 0
            balance_begin = obj.tax_balance_begin or 0
            for period in obj.tax_periods:
                total_dep += period.amount
            book_val = obj.tax_price_computed- (balance_begin + total_dep)

            last_dep = None

            if obj.state == "close":
                book_val = 0
            vals[obj.id] = {
                "tax_accum_dep_val": (balance_begin + total_dep),
                "tax_book_val": book_val,
                "tax_last_dep": last_dep,
            }
        return vals






###################################################################################################
###################################################################################################

###################################################################################################
###################################################################################################

###################################################################################################
###################################################################################################




    
    def get_amount(self, date_from, date_to, compute_type):
        for obj in self:
            # Cast date for compute num_days
            d_from = fields.Date.from_string(date_from)
            year = d_from.year
            y0 = datetime(year, 1, 1)
            y1 = datetime(year, 12, 31)

            d0 = fields.Date.from_string(date_from)
            d1 = fields.Date.from_string(date_to)


            price = 0.0
            if compute_type == 'tax':
                method = obj.tax_method
            elif compute_type == 'accounting':
                method = obj.method

            # Depreciation Method
            if method == "linear":
                year_days = (y1 - y0).days + 1
                num_days = (d1 - d0).days + 1
                # find dep_rate from compute_type
                if compute_type == 'tax':
                    dep_rate = obj.tax_dep_rate
                    price_purchase = obj.tax_price_computed
                    salvage = obj.tax_salvage_value
                    amt = ((price_purchase-salvage) * (dep_rate/100)) *(num_days)/(year_days)
                    day_rate = amt / num_days
                    day_rate2 =99
                elif compute_type == 'accounting':
                    dep_rate = obj.dep_rate
                    salvage = obj.salvage_value
                    price_purchase = obj.price_computed+obj.balance_begin
                    amt = ((price_purchase-salvage) * (dep_rate/100)) * (num_days)/(year_days)
                    day_rate = amt / num_days




                    # total_day  = sum([x.num_of_day for x in obj.acc_periods])

                    start = fields.Date.from_string(obj.date_actual_start)
                    stopx = start+relativedelta(years=int(obj.duration) or 0)

                    # dt = date(start.year ,1,1)
                    total_days = (stopx - start).days 

                    # raise UserError(_('  total_day %d ') % ( total_day,))





                # 4.58  ==      (153+1673


                    period_year_ratio = (1-(obj.num_diff/total_days )) * obj.duration   #4.58

                    # period_year_ratio -760 entires price -241 last month year_days 366
                    dep_rate2 = 100/period_year_ratio  #21.83
                    # price = ((obj.price_computed - salvage ) * (dep_rate2/100))  #39968.08 
                    price = (obj.price_computed - salvage )/period_year_ratio  #39968.08
                    day_rate2 = price * ((num_days)/(year_days))

                    # raise UserError(_('oooooo = %0.6f    xxxxx = %0.6f   dep_rate2 %0.6f   period_year_ratio %0.6f entires    day_rate2 %0.6f    price %0.6f last month year_days  %d') % (obj.price_computed ,(obj.price_computed - salvage),dep_rate2 ,period_year_ratio,day_rate2 ,price,year_days,))



            elif method == "degressive":
                dep_rate = obj.dep_rate
                year_days = (y1 - y0).days + 1
                d_date = fields.Date.from_string(obj.date_purchase)
                # amt = obj.value - (obj.salvage_value or 0)
                amt = obj.price_computed + obj.balance_begin - (obj.salvage_value or 0)
                year_rate = amt * dep_rate / 100
                n = 0
                while d_date < d_from:
                    d_date += relativedelta(months=1)
                    n += 1
                    if n % 12 == 0:
                        amt -= year_rate
                        year_rate = amt * dep_rate / 100
                day_rate = year_rate / year_days
                day_rate2 = 99
            else:
                raise UserError(_("Invalid depreciation method for fixed asset %s" % obj.number))
        return amt, day_rate ,price, day_rate2


    def remove_period(self,compute_type):
        for obj in self:
            # Find period to delete
            dom = [('asset_id','=',obj.id)]
            if compute_type:
                dom.append(['compute_type','=',compute_type])
            period_ids = obj.env["account.asset.depreciation.line"].search(dom)
            if period_ids:
                for period_id in period_ids:
                    self._cr.execute("DELETE FROM account_asset_depreciation_line WHERE id=%s", (period_id.id,))
                    self.invalidate_cache()
        return True

    def _next_date_start(self, date_obj):
        date_stop = date_obj
        date_start = date_stop + relativedelta(days=1)
        return date_start

    def _next_date_stop(self, date_obj):
        date_start = date_obj
        days = self._get_monthrange(date_start)
        date_stop = date_start + relativedelta(months=1)
        if date_start.month != date_stop.month:
            date_stop = date_stop + relativedelta(months=-1,day=days)
        return date_stop

    def _get_monthrange(self, date_obj):
        days = calendar.monthrange(date_obj.year, date_obj.month)[1]
        return days


    def create_account_move(self,date_from,date_to,journal_id,context=None):
        move_id =''
        #add fields Referent by model and id

        period=self.env["account.asset.depreciation.line"].search([('date_from','>=',date_from),('date_to','<=',date_to),('move_id','=',False)])
        if period:
            ds = fields.Date.from_string(date_from)
            date_name = ("Depreciation Record %s") % str(ds.month) + '/' + str(ds.year)
            period_id = str(ds.month) + '/' + str(ds.year)
            vals={
                "journal_id": journal_id,
                "period_id": period_id,
                "date": date_to,
                "line_ids": [],
                "ref": date_name,
                #"aref":aref,
                "origin": self.number ,
            }

            group_cre = {}
            group_de = {}
            for res in period:
                if res.asset_id.state == 'open' and res.compute_type == 'accounting':
                    line_vals = {
                        #"department_id": obj.department_id.id,
                        "analytic_account_id": res.asset_id.account_analytic_id.id,
                        "date": date_to,
                        "ref":'',
                        "name": date_name,
                    }
                    amount = round(res.amount,2)

                    # group data credit
                    account_cre = res.asset_id.accum_dep_account_id
                    key_cre = account_cre.id
                    cre_vals = line_vals
                    cre_vals.update({
                        "account_id": key_cre,
                        "debit": 0.0,
                        "credit": amount,
                    })
                    if key_cre in group_cre:
                        group_cre[key_cre]['credit'] += amount
                    else:
                        group_cre.setdefault(key_cre,{}).update(cre_vals)

                    # group data debit
                    account_de = res.asset_id.dep_exp_account_id
                    key_de = account_de.id
                    de_vals = line_vals
                    de_vals.update({
                        "account_id": key_de,
                        "debit": amount,
                        "credit": 0.0,
                    })
                    if key_de in group_de:
                        group_de[key_de]['debit'] += amount
                    else:
                        group_de.setdefault(key_de,{}).update(de_vals)
            for g_cre in group_cre.values():
                vals['line_ids'].append((0, 0, g_cre))
            for g_de in group_de.values():
                vals['line_ids'].append((0, 0, g_de))
            move_id=self.env["account.move"].create(vals)

            for move in period:
                if move.asset_id.state == 'open' and move.compute_type == 'accounting':
                    move.update({"move_id": move_id.id})
        return move_id

    
    def button_get_sell(self):
        return {
            'name': _('Sell'),
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'account.fixed.asset.sell',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'multi': True,
            'target': 'new',
            'context':"{'action_id':active_id}",
            #'domain': [('id', 'in', [x.id for x in self.payment_ids])],
        }


    
    def button_get_dispose(self):
        return {
            'name': _('Dispose'),
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'account.fixed.asset.dispose',
            'view_id': False,
            'type': 'ir.actions.act_window',
            'multi': True,
            'target': 'new',
            'context':"{'action_id':active_id}",
            #'domain': [('id', 'in', [x.id for x in self.payment_ids])],
        }

    
    def get_amount_depr_accum(self, assets,invoice):
        asset_month_line_obj = self.env['account.asset.depreciation.line']
        amount_depr_accum = 0
        if invoice.invoice_date > assets.date_stop:
            asset_month_line_id = asset_month_line_obj.search(
                                            [ ('asset_id','=',assets.id)
                                            , ('compute_type','=','accounting')
                                            , ('date_from','<=',assets.date_stop)
                                            , ('date_to','>=',assets.date_stop)])
            amount_depr_accum = round(asset_month_line_id.depreciated_value,2)
        else:
            asset_month_line_id = asset_month_line_obj.search(
                                            [ ('asset_id','=',assets.id)
                                            , ('compute_type','=','accounting')
                                            , ('date_from','<=',invoice.invoice_date)
                                            , ('date_to','>=',invoice.invoice_date)])

            date_stop = fields.Date.from_string(invoice.invoice_date)
            date_start = fields.Date.from_string(assets.date_actual_start)
            if asset_month_line_id:
                depr_per_day = asset_month_line_id.amount / asset_month_line_id.num_of_day
            else:
                depr_per_day = assets.depr_per_day
            num_of_day = (date_stop - date_start).days +1
            depr = (depr_per_day*num_of_day) + assets.balance_begin
            amount_depr_accum = round(depr,2)

        return amount_depr_accum

    def move_line_get_asset(self,invoice):
        asset_obj = self.env['account.asset.asset']

        #add fields Referent by model and id
        aref = 'account.invoice,%s'%(invoice.id)

        # Support Asset with relation
        asset_ids = asset_obj.search([('out_invoice_id','=',invoice.id)])
        raise UserError(_('Please XXXXXXXXXXXXXvoice lines. %s') % (asset_ids))

        if asset_ids:
            account_name =''
            if not account_name:
                seq = invoice.journal_id.sequence_id.code
                sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',asset_ids.company_id.id)])
                sequence_id = sequence_id and sequence_id[0] or False
                if sequence_id:
                    name = sequence_id.with_context(ir_sequence_date=invoice.invoice_date).next_by_id()
                else:
                    raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
                account_name = name

            ctx = invoice.invoice_date

            amount_depr_accum = 0.0
            net_amt = 0.0
            amount_purchase = 0.0
            amount_tax = 0.0
            sale_amt = invoice.amount_untaxed
            amount_tax = invoice.amount_tax
            for asset in asset_ids:
                amount_depr_accum = asset.get_amount_depr_accum(asset,invoice)
                amount_purchase = asset.value
                net_amt =  round(sale_amt + amount_depr_accum,2) #amount_purchase-amount_depr_accum
                profit_amt = round(amount_purchase - net_amt,2) #sale_amt-net_amt

                vals={
                    "name": account_name,
                    "ref":  _("Account Depr") + asset.name,
                    "journal_id": invoice.journal_id.id,
                    "date": ctx,
                    'company_id':invoice.company_id.id,
                    'state':'posted',
                    'line_ids': [],
                    "origin": invoice.number,
                    "aref":aref,
                    'partner_id': invoice.partner_id.id,
                    'department_id': self.department_id.id or False,
                    'project_id': self.project_id.id or False,

                }

                for vat in invoice.vat_lines:
                    line_vals={
                        'name': _("Account Depr") + asset.name,
                        'debit': 0.0,
                        'credit': vat.amount,
                        'account_id': vat.account_id.id,
                        "date": vat.date,
                        'analytic_account_id':asset.account_analytic_id.id,
                        'partner_id': invoice.partner_id.id,
                    }
                    vals['line_ids'].append((0, 0, line_vals))

                line_vals={
                    'account_id': asset.fixed_asset_account_id.id,
                    'name': _("Asset ") + asset.name,
                    'credit': amount_purchase,
                    'debit':0.0,
                    "date": ctx,
                    'analytic_account_id':False,
                    'partner_id': invoice.partner_id.id,
                }
                vals['line_ids'].append((0, 0, line_vals))

                if profit_amt <0:
                    line_vals={
                        'account_id':asset.account_loss_id.id,
                        'name': _("Gain/Loss ") + asset.name,
                        'credit': profit_amt * -1,
                        'debit': 0.00,
                        "date": ctx,
                        'analytic_account_id': invoice.invoice_line_ids.account_analytic_id.id,
                        'partner_id': invoice.partner_id.id,
                    }
                    vals['line_ids'].append((0, 0, line_vals))

                if profit_amt >0:
                    line_vals={
                        'account_id':asset.account_profit_id.id,
                        'name': _("Gain/Loss ") + asset.name,
                        'credit': 0.00,
                        'debit': profit_amt,
                        "date": ctx,
                        'analytic_account_id': invoice.invoice_line_ids.account_analytic_id.id,
                        'partner_id': invoice.partner_id.id,
                    }
                    vals['line_ids'].append((0, 0, line_vals))

                line_vals={
                    'name': _("Account Depr") + asset.name,
                    'debit': amount_depr_accum,
                    'credit':0.0,
                    "date": ctx,
                    'account_id': asset.accum_dep_account_id.id,
                    #'analytic_account_id':asset.account_analytic_id.id,
                    'partner_id': invoice.partner_id.id,
                }
                vals['line_ids'].append((0, 0, line_vals))

                line_vals={
                    'name': _("Account Depr") + asset.name,
                    'debit': sale_amt + amount_tax,
                    'credit':0.0,
                    "date": ctx,
                    'account_id': invoice.partner_id.property_account_receivable_id.id,
                    #'analytic_account_id':asset.account_analytic_id.id,
                    'partner_id': invoice.partner_id.id,
                }
                vals['line_ids'].append((0, 0, line_vals))

            move_id=self.env["account.move"].create(vals)
            invoice.update({"state":"open","move_id":move_id.id})

            #asset_ids.update({"state":"open","move_id":move_id.id})
            #self.update({"state":"open"})

        return True

    def preview_move_line_get_asset(self,invoice):
        asset_obj = self.env['account.asset.asset']

        asset_ids = asset_obj.search([('out_invoice_id','=',invoice.id)])

        if asset_ids:
            account_name =''

            ctx = invoice.invoice_date

            amount_depr_accum = 0.0
            net_amt = 0.0
            amount_purchase = 0.0
            amount_tax = 0.0
            sale_amt = invoice.amount_untaxed
            amount_tax = invoice.amount_tax
            for asset in asset_ids:
                amount_depr_accum = asset.get_amount_depr_accum(asset,invoice)
                amount_purchase = asset.value
                net_amt =  round(sale_amt + amount_depr_accum,2) #amount_purchase-amount_depr_accum
                profit_amt = round(amount_purchase - net_amt,2) #sale_amt-net_amt

                vals={
                    "name": account_name,
                    "ref":  _("Account Depr") + asset.name,
                    "date": ctx,
                    'company_id':invoice.company_id.id,
                    'line_ids': [],
                    'partner_id': invoice.partner_id.id,
                    "journal_id": invoice.journal_id.id,
                    'invoice_id': invoice.id,
                }

                for vat in invoice.vat_lines:
                    line_vals={
                        'name': _("Account Depr") + asset.name,
                        'debit': 0.0,
                        'credit': vat.amount,
                        'account_id': vat.account_id.id,
                        "date": vat.date,
                        'partner_id': invoice.partner_id.id,
                        'invoice_id': invoice.id
                    }
                    vals['line_ids'].append((0, 0, line_vals))

                line_vals={
                    'account_id': asset.fixed_asset_account_id.id,
                    'name': _("Asset ") + asset.name,
                    'credit': amount_purchase,
                    'debit':0.0,
                    "date": ctx,
                    'invoice_id': invoice.id,
                    'partner_id': invoice.partner_id.id,
                }
                vals['line_ids'].append((0, 0, line_vals))

                if profit_amt <0:
                    line_vals={
                        'account_id':asset.account_loss_id.id,
                        'name': _("Gain/Loss ") + asset.name,
                        'credit': profit_amt * -1,
                        'debit': 0.00,
                        "date": ctx,
                        'invoice_id': invoice.id,
                        'partner_id': invoice.partner_id.id,
                    }
                    vals['line_ids'].append((0, 0, line_vals))

                if profit_amt >0:
                    line_vals={
                        'account_id':asset.account_profit_id.id,
                        'name': _("Gain/Loss ") + asset.name,
                        'credit': 0.00,
                        'debit': profit_amt,
                        "date": ctx,
                        'invoice_id': invoice.id,
                        'partner_id': invoice.partner_id.id,
                    }
                    vals['line_ids'].append((0, 0, line_vals))

                line_vals={
                    'name': _("Account Depr") + asset.name,
                    'debit': amount_depr_accum,
                    'credit':0.0,
                    "date": ctx,
                    'invoice_id': invoice.id,
                    'account_id': asset.accum_dep_account_id.id,
                    'partner_id': invoice.partner_id.id,
                }
                vals['line_ids'].append((0, 0, line_vals))

                line_vals={
                    'name': _("Account Depr") + asset.name,
                    'debit': sale_amt + amount_tax,
                    'credit':0.0,
                    "date": ctx,
                    'invoice_id': invoice.id,
                    'account_id': invoice.partner_id.property_account_receivable_id.id,
                    'partner_id': invoice.partner_id.id,
                }
                vals['line_ids'].append((0, 0, line_vals))

            self.env["account.move.preview"].create(vals)
        return True

    @api.model
    def create(self, vals):
        asset = super(AccountAssetAsset, self).create(vals)
        asset._set_sequence('')
        return asset

    
    def write(self, vals):
        res = super(AccountAssetAsset, self).write(vals)
        return res

    def _set_sequence(self,val):
        if not self:
           return
        if not val:
            if self.number == '/':
                self.number = '/'
                self.price_purchase = self.value
        else:
            if not self.number or str(self.number).lower() in ('new', '/', False):
                if self.asset_type =="component":
                    seq = self.env['account.asset.asset'].search([('parent_id','=',self.parent_id.id)])
                    if seq:
                        num = 0
                    else:
                        num = 1

                    for seq_num in seq:
                        if seq_num.state =='open':
                            num += 1

                    if num == 0:
                        num = 1

                    if self.parent_id.state != 'open':
                        raise UserError(_('Check State Parent Again !'))
                    else:
                        num_str=str(num)
                        if len(num_str)==1:
                            number = '%s-00%s'%(self.parent_id.number,num)
                        elif len(num_str)==2:
                            number = '%s-0%s'%(self.parent_id.number,num)
                        elif len(num_str)==3:
                            number = '%s-%s'%(self.parent_id.number,num)
                        else:
                            number = '%s-%s'%(self.parent_id.number,num)

                else:
                    seq = self.category_id.sequence_id.code
                    sequence_id = self.env['ir.sequence'].search([('code','=',seq)])
                    sequence_id = sequence_id and sequence_id[0] or False
                    if sequence_id:
                        number = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
                    else:
                        raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
                self.number = number
                self.code = number
        return True


    @api.depends('name', 'code')
    def name_get(self):
        result = []
        for asset in self:
            name =  asset.name
            if asset.code:
                name = '[%s] %s' % (asset.code , asset.name)
            result.append((asset.id, name))
        return result


    @api.model
    def _name_search(self, name, args=None, operator='ilike', limit=100, name_get_uid=None):
        args = args or []
        domain = []
        if name:
            domain = ['|', ('code', '=ilike', name.split(' ')[0] + '%'), ('name', operator, name)]
            if operator in expression.NEGATIVE_TERM_OPERATORS:
                domain = ['&', '!'] + domain[1:]
        asset_ids = self._search(expression.AND([domain, args]), limit=limit, access_rights_uid=name_get_uid)
        return models.lazy_name_get(self.browse(asset_ids).with_user(name_get_uid))






class AccountAssetCategory(models.Model):
    _inherit = 'account.asset.category'

    #fields
    code = fields.Char("Code", required=False,index=True,)
    name = fields.Char("Name", required=True,index=True,)
    duration = fields.Integer("Duration", required=False)
    description = fields.Text("Description (Year)")
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env['res.company']._company_default_get('account.fixed.asset.category'),index=True,)

    tax_dep_rate = fields.Float("Tax Depreciation Rate (%)", required=False)
    tax_duration = fields.Integer("Tax Duration (Year)", required=False)
    tax_method = fields.Selection([('linear', 'Linear'), ('degressive', 'Degressive')], string='Tax Computation Method', required=False, default='linear',index=True,)

    dep_rate = fields.Float("Depreciation Rate (%)", required=False)
    duration = fields.Integer("Duration (Year)", required=False)
    #dep_method = fields.Selection([("line", "Straight Line"), ("decline", "Declining Balance")], "Depreciation Method", required=False)

    ### No use
    #tax_dep_method = fields.Selection([("line", "Straight Line"), ("decline", "Declining Balance")], "Tax Depreciation Method", required=False)
    ###

    tax_method_progress_factor = fields.Float('Tax Degressive Factor', default=0.3)
    salvage_rate = fields.Float("Salvage Rate (%)",default = 1.0)
    sequence_id = fields.Many2one("ir.sequence", "Sequence", required=False, index=True,)

    account_profit_id = fields.Many2one("account.account","Gain from Asset Account",domain=[('deprecated', '=', False)],required=False, index=True,)
    account_loss_id = fields.Many2one("account.account","Loss from Asset Account",domain=[('deprecated', '=', False)],required=False, index=True,)
    tax_id = fields.Many2one("account.tax","Output Vat",required=False, index=True,)

    account_depreciation_id = fields.Many2one('account.account', string='Depreciation Entries: Asset Account', required=False, domain=[('internal_type','=','other'), ('deprecated', '=', False)], help="Account used in the depreciation entries, to decrease the asset value.", index=True,)
    account_depreciation_expense_id = fields.Many2one('account.account', string='Depreciation Entries: Expense Account', required=False, domain=[('internal_type','=','other'), ('deprecated', '=', False)], oldname='account_income_recognition_id', help="Account used in the periodical entries, to record a part of the asset as expense.", index=True,)

    @api.onchange('duration')
    def onchange_duration(self):
        if not self.duration:
            return
        self.update({
            "dep_rate": (100 / self.duration),
        })

    @api.onchange('dep_rate')
    def onchange_dep_rate(self):
        if not self.dep_rate:
            return
        self.update({
            "duration" : int(100 / self.dep_rate),
        })

    @api.onchange('tax_duration')
    def onchange_tax_duration(self):
        if not self.tax_duration:
            return
        self.update({
            "tax_dep_rate": (100 / self.tax_duration),
        })

    @api.onchange('tax_dep_rate')
    def onchange_tax_dep_rate(self):
        if not self.tax_dep_rate:
            return
        self.update({
            "tax_duration": int(100 / self.tax_dep_rate),
        })

    def name_get(self):
        result = []
        for account in self:
            name = account.code or '' + ' ' + account.name
            result.append((account.id, name))
        return result

    @api.returns('self', lambda value: value.id)
    def copy(self, default=None):
        default = dict(default or {})
        if default.get('code', False):
            return super(AccountAssetCategory, self).copy(default)
        try:
            default['code'] = (str(int(self.code) + 10) or '').zfill(len(self.code))
            default.setdefault('name', _("%s (copy)") % (self.name or ''))
            while self.env['account.account'].search([('code', '=', default['code']),
                                                      ('company_id', '=', default.get('company_id', False) or self.company_id.id)], limit=1):
                default['code'] = (str(int(default['code']) + 10) or '')
                default['name'] = _("%s (copy)") % (self.name or '')
        except ValueError:
            default['code'] = _("%s (copy)") % (self.code or '')
            default['name'] = self.name
        return super(AccountAssetCategory, self).copy(default)




class FixedAssetPeriod(models.Model):
    _name = "account.fixed.asset.period"
    _order = "asset_id,date_to"


    #fields
    name = fields.Char("Period", required=True,index=True,)
    asset_id = fields.Many2one("account.asset.asset", "Fixed Asset", required=True, on_delete="cascade",index=True,)
    date_from = fields.Date("Start Date", required=True,index=True,)
    date_to = fields.Date("Stop Date", required=True,index=True,)
    amount = fields.Float("Depr. Amount", required=True)
    amount_per_day = fields.Float("Depr. Amount / Day",)
    num_of_day = fields.Integer("Compute Days",)
    move_id = fields.Many2one("account.move", "Journal Entry", on_delete="cascade",index=True,)
    compute_type = fields.Selection([("accounting", "Accounting"), ("tax", "Tax")], "Compute Type", required=True,index=True)
    asset_move_id = fields.Many2one("account.fixed.asset.move", "Fixed Asset Move", index=True)
    amount_accum = fields.Float(string="Accum Depr.")
    amount_net_value = fields.Float(string="Net Value")

    
    def name_get(self):
        res = []
        groups = {}
        for obj in self:
            name = obj.name
            if not res:
                res.append((obj.id, name))
                vals = {'name': name}
                groups = vals
            else:
                #for _re in res:
                if name in groups['name']:
                    continue
                else:
                    vals = {'name': name}
                    groups = vals
                    res.append((obj.id, name))
        return res

class FixedAssetMove(models.Model):
    _name = "account.fixed.asset.move"
    _name_field = "date"
    _order = "date desc"

    #fields
    lines = fields.One2many("account.asset.depreciation.line", "asset_move_id", "Depreciation Move", readonly=True)
    date = fields.Date("Date", required=True, readonly=True,index=True,)
    move_id = fields.Many2one("account.move", "Journal Entry", readonly=True,index=True,)
    company_id = fields.Many2one("res.company", "Company", readonly=True,index=True,)

    
    def action_create_move(self):
        settings = self.env["settings"].browse(1)
        journal_id = settings.general_journal_id.id
        if not journal_id:
            raise UserError(_("General journal not found"))

        for obj in self.browse(ids):
            move_vals = {
                "date": obj.date,
                "journal_id": journal_id,
                "narration": "Fixed asset depreciation",
                "lines": [],
            }
            lines = []
            for period in obj.lines:
                asset = period.asset_id
                line_vals = {
                    "description": asset.categ_id.name,
                    "account_id": asset.dep_exp_account_id.id,
                    "debit": period.amount,
                    "credit": 0,
                }
                lines.append(line_vals)
                line_vals = {
                    "description": asset.categ_id.name,
                    "account_id": asset.accum_dep_account_id.id,
                    "debit": 0,
                    "credit": period.amount,
                }
                lines.append(line_vals)

            # Group Journal Item
            groups = {}
            for line_vals in lines:
                k = (line_vals["description"], line_vals["account_id"])
                if k not in groups:
                    groups[k] = 0
                groups[k] += line_vals["debit"] - line_vals["credit"]
            for (desc, account_id), amt in sorted(groups.items()):
                move_vals["lines"].append(("create", {
                    "description": desc,
                    "account_id": account_id,
                    "debit": amt > 0 and amt or 0,
                    "credit": amt < 0 and -amt or 0,
                }))
            move_id = self.env["account.move"].create(move_vals)
            obj.write({'move_id':move_id})

        return move_id

class DepreciationMove(models.Model):
    _name = "account.fixed.asset.depreciation.move"
    _string = "Depreciation Moves"

    #fields
    date_from = fields.Date("From Date",index=True, )
    date_to = fields.Date("To Date", required=True,index=True,)
    auto_post = fields.Boolean("Auto Post",)

class Depreciation(models.Model):
    _name = "account.fixed.asset.depreciation"
    _string = "Depreciation"

    #fields
    date_to = fields.Date("To Date", required=True, index=True,)
    _transient = True

    
    def get_date_to(self):
        month = int(datetime.now().strftime("%m"))
        year = int(datetime.now().strftime("%Y"))
        day = calendar.monthrange(year, month)[1]
        last_date = "%s-%s-%s" % (year, month, day)
        return last_date

    
    def update(self):
        for obj in self:
            asset_ids = self.env["account.asset.asset"].search([["state", "=", "draft"]])
            self.env["account.asset.asset"].depreciate(asset_ids, obj.date_to)
            return {
                "next": {
                    "name": "fixed_asset",
                    "mode": "list",
                },
                "flash": "All registered assets are depreciated to %s" % obj.date_to,
            }


# class FixedAssetDispose(models.Model):
#     _name = "account.fixed.asset.dispose"

#     #fields
#     asset_id = fields.Many2one("account.asset.asset", "Asset", readonly=True,index=True)
#     date = fields.Date("Date", required=True,index=True)
#     loss_acc_id = fields.Many2one("account.account", "Loss Account",domain=[('deprecated', '=', False)], required=True,index=True,)

class FixedAssetLocation(models.Model):
    #not use account.fixed.asset.location
    _name = "account.fixed.asset.location"
    _order = "code desc"

    name = fields.Char("Name", required=True)
    code = fields.Char("Code", required=True)
    address_id = fields.Char("Address", )

class AccountAssetDepreciationLine(models.Model):
    _inherit = 'account.asset.depreciation.line'
    _order = "date_from asc"

    date_from = fields.Date("Start Date", required=False , index=True,store = True)
    date_to = fields.Date("Stop Date", required=False, index=True,store=True)
    amount_per_day = fields.Float("Depreciation / Day",required=False)

    amount_per_day2 = fields.Float("Depreciation / Day",required=False)
    amount2 = fields.Float(string='Current Depreciation', digits=0, required=False)


    amount_ = fields.Monetary(related='amount', string='Current Depreciation', digits=dp.get_precision('Account'), store=True)

    
    # remaining_value_ = fields.Monetary(related='remaining_value',string='Next Period Depreciation', digits=dp.get_precision('Account'))
    depreciated_value_ = fields.Monetary(related='depreciated_value', string='Cumulative Depreciation', digits=dp.get_precision('Account'), store=True)


    num_of_day = fields.Integer("Compute Days",required=False)
    compute_type = fields.Selection([("accounting", "Accounting"), ("tax", "Tax")], "Compute Type", required=False , index=True,)
    asset_move_id = fields.Many2one("account.fixed.asset.move", "Fixed Asset Move",required=False, index=True,)


    
    def create_move(self, post_move=True):

        # depreciation_date =  self.env.context.get('accounting_date') 
        # raise UserError(_('You should depreciation_date  %s depreciation entires last month') % (depreciation_date))
        created_moves = self.env['account.move']
        prec = self.env['decimal.precision'].precision_get('Account')
        for line in self:
            if line.move_id:
                raise UserError(_('This depreciation is already linked to a journal entry! Please post or delete it.'))
            category_id = line.asset_id.category_id
            depreciation_date = self.env.context.get('depreciation_date') or line.depreciation_date or line.date_to or fields.Date.context_today(self)
            accounting_date = self.env.context.get('accounting_date') 
            


            company_currency = line.asset_id.company_id.currency_id
            current_currency = line.asset_id.currency_id
            amount = current_currency.with_context(date=depreciation_date).compute(line.amount_, company_currency)
            asset_name = line.asset_id.name + ' (%s/%s)' % (line.sequence, len(line.asset_id.depreciation_line_ids))
            department_id = line.asset_id.department_id and line.asset_id.department_id.id or False
            branch_id = line.asset_id.branch_id and line.asset_id.branch_id.id or False
            move_line_1 = {
                'name': asset_name,
                'account_id': category_id.account_depreciation_id.id,
                'debit': 0.0 if float_compare(amount, 0.0, precision_digits=prec) > 0 else -amount,
                'credit': amount if float_compare(amount, 0.0, precision_digits=prec) > 0 else 0.0,
                'journal_id': category_id.journal_id.id,
                'partner_id': line.asset_id.partner_id.id,
                'department_id': department_id,
                'branch_id': branch_id,
                'analytic_account_id': category_id.account_analytic_id.id if category_id.type == 'sale' else False,
                'currency_id': company_currency != current_currency and current_currency.id or False,
                'amount_currency': company_currency != current_currency and - 1.0 * line.amount or 0.0,
            }
            move_line_2 = {
                'name': asset_name,
                'account_id': category_id.account_depreciation_expense_id.id,
                'credit': 0.0 if float_compare(amount, 0.0, precision_digits=prec) > 0 else -amount,
                'debit': amount if float_compare(amount, 0.0, precision_digits=prec) > 0 else 0.0,
                'journal_id': category_id.journal_id.id,
                'partner_id': line.asset_id.partner_id.id,
                'department_id': department_id,
                'branch_id': branch_id,
                'analytic_account_id': category_id.account_analytic_id.id if category_id.type == 'purchase' else False,
                'currency_id': company_currency != current_currency and current_currency.id or False,
                'amount_currency': company_currency != current_currency and line.amount or 0.0,
            }
            move_vals = {

                'type': 'entry',
                'ref': line.asset_id.code,
                'date': accounting_date or depreciation_date or False,
                'department_id': department_id,
                'branch_id': branch_id,
                'journal_id': category_id.journal_id.id,
                'line_ids': [(0, 0, move_line_1), (0, 0, move_line_2)],
            }
            move = self.env['account.move'].create(move_vals)
            # raise ValidationError(_('You should depreciation_date  %s  %s depreciation entires last month') % (accounting_date,move.date))  
            line.write({'move_id': move.id, 'move_check': True})
            created_moves |= move
            if accounting_date :
                post_move=True
            else:
                post_move=False

            if post_move and created_moves:
                created_moves.post()
            # else:
            #     created_moves.unpost()


        # if post_move and created_moves:
        #     created_moves.filtered(lambda m: any(m.asset_depreciation_ids.mapped('asset_id.category_id.open_asset'))).post()
        return [x.id for x in created_moves]










    @api.model
    def create(self, vals):
        DepreciationLine = super(AccountAssetDepreciationLine, self).create(vals)
        return DepreciationLine


    
    def unlink(self,_unlink = None):
        for record in self:
            if record.move_check:
                if record.asset_id.category_id.type == 'purchase':
                    msg = _("You cannot delete posted depreciation lines.")
                else:
                    msg = _("You cannot delete posted installment lines.")
                raise UserError(msg)
            elif record.asset_id.category_id.type == 'purchase':
                if not _unlink:
                    return []
                else:
                    return self.unlink()
        return super(AccountAssetDepreciationLine, self).unlink()
