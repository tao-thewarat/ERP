# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import RedirectWarning, UserError, ValidationError
from dateutil.relativedelta import relativedelta
import calendar
from datetime import date,datetime, timedelta
import time
from pytz import timezone


class AccountAssetPost(models.TransientModel):
    """
    This wizard will confirm the all the selected draft invoices
    """

    _name = "account.asset.post"
    _description = "Confirm the selected Category"



    def _sel_monthyear(self):
        months_choices = []
        x = datetime.now()
        for i in range(1,13):
            mmyyyy = '%s/%s' % (str(x.year),str(i).zfill(2))
            months_choices.append((str(i), mmyyyy))
			
        return months_choices


    def _sel_monthyear(self):
        months_choices = []
        for i in range(1,13):
            months_choices.append((str(i), datetime(2019, i, 1).strftime('%B')))
			
        return months_choices

    def _sel_year(self):
        y = (datetime.now(timezone('UTC'))).strftime('%Y')
        m = (datetime.now(timezone('UTC'))).strftime('%m')
        if (int(float(m)) >= 10):
            y = int(float(y)) + 1
        data = []
        for x in range(-2, 2):
            data.append((str(int(y) + x ), str(int(y) + x )))
        return data


    # period_yyyymm = fields.Selection(selection = _sel_monthyear, string="Period" ,default=lambda *a: str(int(time.strftime('%m'))) )


    period_yyyymm = fields.Selection(selection = _sel_monthyear, string="Month-Year" ,default=lambda *a: str(int(time.strftime('%m'))) )
    crm_year = fields.Selection(selection = _sel_year, string="Year" ,default=lambda *a: time.strftime('%Y'))

    date_from = fields.Date(string="Date Start"  ,default=lambda *a: time.strftime('%Y-%m-01'))
    date_to = fields.Date(string="Date End" ,default=datetime.today())

    accounting_date = fields.Date(string="Date End" ,default=datetime.today())

    @api.onchange('crm_year','period_yyyymm')
    def onchange_mmyy(self):

        if self.crm_year and self.period_yyyymm :
            yy = int(self.crm_year)
            mm = int(self.period_yyyymm)
            d1 = date(yy,mm,  1)
            d2 = date(yy,mm,  calendar.monthrange(yy, mm)[1]) 
            # if d2 >= datetime.now().date() and d1 <= datetime.now().date() :
            #     d2 = datetime.today()
				
            self.update({'date_from': d1,'date_to': d2})



    @api.multi
    def post_period(self):
        context = dict(self._context,accounting_date = self.accounting_date)
        active_ids = context.get('active_ids', []) or []

        # datex = date(int(self.period_yyyymm[0:4]),int(self.period_yyyymm[5:]),1)

        for record in self.env['account.asset.asset'].browse(active_ids):
            if record.state != 'open':
                raise UserError(_("Selected Asset(s) cannot  be Posted as they are not in 'Registered' state."))

            category_id = record.category_id
            date_from = self.date_from
            date_to = self.date_to

            journal_id = category_id.journal_id.id
            # record.create_account_move(date_from,date_to,journal_id)
            record.with_context(context)._compute_entries(date_to , group_entries=False)

        return {'type': 'ir.actions.act_window_close'}

    @api.multi
    def button_dummy(self):
        return {'type': 'ir.actions.do_nothing'}

class FixedAssetDispose(models.TransientModel):
    _name = "account.fixed.asset.dispose"

    def _get_id(self):
        return self._context.get('action_id')

    @api.multi
    @api.depends('asset_id','date')
    def get_amount_depr_accum(self):
        amount_depr_accum = 0.0
        remaining_value = 0.0
        asset_id = self._context.get('action_id')
        assets = self.env['account.asset.asset'].browse(asset_id)
        date = self.date
        asset_month_line_obj = self.env['account.asset.depreciation.line']
        if date >= assets.date_stop:
            asset_month_line_id = asset_month_line_obj.search(
                                        [ ('asset_id','=',assets.id)
                                        , ('compute_type','=','accounting')
                                        , ('date_from','<=',assets.date_stop)
                                        , ('date_to','>=',assets.date_stop)])
            amount_depr_accum = round(asset_month_line_id.depreciated_value,2)
            remaining_value = round(asset_month_line_id.remaining_value,2)
        else:
            asset_month_line_id = asset_month_line_obj.search(
                                            [ ('asset_id','=',assets.id)
                                            , ('compute_type','=','accounting')
                                            , ('date_from','<=',date)
                                            , ('date_to','>=',date)])
            if asset_month_line_id:
                date_start = (datetime.strptime(assets.date_actual_start, "%Y-%m-%d"))
                date_stop = (datetime.strptime(date,"%Y-%m-%d"))
                num_of_day = (date_stop - date_start).days +1
                depr_per_day = asset_month_line_id.amount/asset_month_line_id.num_of_day
                depr = (depr_per_day*num_of_day)
                amount_depr_accum = round(depr + assets.balance_begin,2)
                remaining_value = round(assets.price_computed - amount_depr_accum,2)
        self.amount_per_day = amount_depr_accum
        self.remaining_value = remaining_value

    @api.multi
    @api.depends('asset_id','date')
    def _compute_gain_loss_accum(self):
        self.amount_gain_loss = round(self.amount_per_day-self.asset_id.price_computed,2)
    #fields


    asset_id = fields.Many2one("account.asset.asset",string= "Asset",default = _get_id, readonly=True)
    date = fields.Date("Date", copy=False, index=True, default=fields.Date.context_today, required=True)
    loss_acc_id = fields.Many2one("account.account", "Loss Account", required=True)
    amount_per_day = fields.Float("Depr. Amount",compute ="get_amount_depr_accum")
    remaining_value = fields.Float(string="Next Period Depreciation",compute ="get_amount_depr_accum")
    amount_gain_loss = fields.Float(string="Gain/Loss Amount",compute="_compute_gain_loss_accum")


    @api.multi
    def get_last_date(self, assets, date):
        dispose_date = datetime.strptime(date,"%Y-%m-%d")
        date_from = '%s-%s-0%s'%(dispose_date.year,dispose_date.month,1)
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
    def btn_dispose(self):
        asset_month_line_obj = self.env['account.asset.depreciation.line']
        for wiz in self:
            asset = wiz.asset_id
            date = wiz.date
            dispose_date = datetime.strptime(wiz.date,"%Y-%m-%d")
            end_month = calendar.monthrange(dispose_date.year,dispose_date.month)

            check_last_date = wiz.get_last_date(asset,date)

            if check_last_date == 0:
                raise UserError(_('You should create depreciation entires last month'))

            move_id = False

            asset_month_line_id = asset_month_line_obj.search(
                                            [ ('asset_id','=',wiz.asset_id.id)
                                            , ('compute_type','=','accounting')
                                            , ('date_from','<=',date)
                                            , ('date_to','>=',date)])

            if dispose_date.day != end_month[1]: ###not end month-
                move_id = self.create_account_move(asset,date)
                asset_month_line_id.update({'move_id':move_id})
                je_over_month = self.check_over_je(asset,date)
                wiz.move_line_get_asset()
            else:
                je_current_month = self.check_je_current(asset,date)
                wiz.move_line_get_asset()

            # Update move_id to asset
            asset_month_line_id = asset_month_line_obj.search(
                                            [ ('asset_id','=',wiz.asset_id.id)
                                            , ('compute_type','=','accounting')
                                            , ('date_from','<=',date)
                                            , ('date_to','>=',date)])
        return True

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

    @api.multi
    def check_je_current(self,asset,date):
        asset_month_line_obj = self.env['account.asset.depreciation.line']
        asset_month_line_id = asset_month_line_obj.search(
                                        [ ('asset_id','=',asset.id)
                                        , ('date_from','<=',date)
                                        , ('date_to','>=',date)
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
    def check_over_je(self,asset,date):
        asset_month_line_obj = self.env['account.asset.depreciation.line']
        asset_month_line_ids = asset_month_line_obj.search(
                                        [ ('asset_id','=',asset.id)
                                        , ('date_to','>',date)
                                        , ('compute_type','=','accounting')])

        for asset_month_line in asset_month_line_ids:
            asset_month_line_objs = asset_month_line_obj.browse(asset_month_line.id)
            for line_id in asset_month_line_objs:
                if line_id.move_id.state =='posted':
                    #asset.update({'state': 'close'})
                    raise UserError(_('This Assets has been created depreciation entires in previos period.\n You cannot sale this assets'))
        return True

    @api.multi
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
            "origin": asset.number,
        }

        # Get amount
        #num_of_day = datetime.datetime.now().day
        num_of_day = datetime.strptime(date, "%Y-%m-%d").date().day
        depr_per_day = asset.depr_per_day
        depr = depr_per_day*num_of_day
        amt = self.get_amount_depr_accum_2(asset,date)

        #Debit
        line_vals={
            "account_id": asset.dep_exp_account_id.id,
            "debit": amt,
            "credit": 0.0,
            #"department_id": obj.department_id.id,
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
            #"department_id": obj.department_id.id,
            "analytic_account_id": asset.account_analytic_id.id,
            "date": date,
            "ref":'',
            "name": date_name,
        }
        vals['line_ids'].append((0, 0, line_vals))

        move_id=self.env["account.move"].create(vals)
        return move_id

    #@api.multi
    #def get_amount_depr_accum_2(self, assets,date):
        #asset_month_line_obj = self.env['account.fixed.asset.period']

        #asset_month_line_id = asset_month_line_obj.search(
                                        #[ ('asset_id','=',assets.id)
                                        #, ('compute_type','=','accounting')
                                        #, ('date_from','<=',date)
                                        #, ('date_to','>=',date)])
        #if asset_month_line_id:
            #depr_per_day = asset_month_line_id.amount/asset_month_line_id.num_of_day
        #else:
            #depr_per_day = assets.depr_per_day


        #date_start = (datetime.strptime(assets.date_actual_start, "%Y-%m-%d"))
        #date_stop = (datetime.strptime(date,"%Y-%m-%d"))

        #num_of_day = (date_stop - date_start).days
        #if num_of_day ==0:
            #num_of_day += 1
        #depr = (depr_per_day*num_of_day) + assets.balance_begin
        #amount_depr_accum = round(depr,2)

        #return amount_depr_accum

    def move_line_get_asset(self):
        lines=[]

        if self.asset_id:
            account_name =''
            if not account_name:
                seq = self.asset_id.category_id.journal_id.sequence_id.code
                sequence_id = self.env['ir.sequence'].search([('code','=',seq),('company_id','=',self.asset_id.company_id.id)])
                sequence_id = sequence_id and sequence_id[0] or False
                if sequence_id:
                    name = sequence_id.with_context(ir_sequence_date=self.date).next_by_id()
                else:
                    raise UserError(_('Please set %s sequence (Sequence Code : %s)'%(seq.replace("."," "),seq)))
                account_name = name

            ctx = self.date

            amount_depr_accum = 0.0
            net_amt = 0.0
            amount_purchase = 0.0
            for asset in self.asset_id:
                amount_depr_accum = self.amount_per_day
                amount_purchase = asset.price_computed
                amount_dispose =  round(amount_purchase - amount_depr_accum,2)

                vals={
                    "name": account_name,
                    "ref":  _("Account Depr") + asset.name,
                    "journal_id": asset.category_id.journal_id.id,
                    "date": ctx,
                    'company_id':asset.company_id.id,
                    'state':'posted',
                    'line_ids': [],
                }

                line_vals={
                    'account_id': asset.fixed_asset_account_id.id,
                    'name': _("Asset ") + asset.name,
                    'credit': amount_purchase,
                    'debit':0.0,
                    "date": ctx,
                    'analytic_account_id':False,
                }
                vals['line_ids'].append((0, 0, line_vals))

                if amount_depr_accum > 0:
                    line_vals={
                        'name': _("Account Depr") + asset.name,
                        'debit': amount_depr_accum,
                        'credit':0.0,
                        "date": ctx,
                        'account_id': asset.accum_dep_account_id.id,
                        'analytic_account_id':asset.account_analytic_id.id,
                    }
                    vals['line_ids'].append((0, 0, line_vals))

                line_vals={
                    'name': _("Account Depr") + asset.name,
                    'debit': amount_dispose,
                    'credit':0.0,
                    "date": ctx,
                    'account_id': self.loss_acc_id.id,
                    'analytic_account_id':asset.account_analytic_id.id,
                }
                vals['line_ids'].append((0, 0, line_vals))
            move_id=self.env["account.move"].create(vals)
            asset.update({"move_id_dispose": move_id.id,
                          "state": 'dispose',
                          "date_dispose": ctx,
                  })

        return True

