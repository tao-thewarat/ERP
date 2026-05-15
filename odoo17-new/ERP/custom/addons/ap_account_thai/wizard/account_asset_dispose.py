# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import RedirectWarning, UserError, ValidationError
from dateutil.relativedelta import *
from datetime import *
import calendar


class FixedAssetDispose(models.TransientModel):
    _name = "account.fixed.asset.dispose"

    def _get_id(self):
        return self._context.get('action_id')

    @api.model
    def default_get(self, fields):

        active_ids = self._context.get('active_ids')

        # Check for selected invoices ids
        if not active_ids:
            raise UserError(_("Programming error: wizard action executed without active_ids in context."))
        assets = self.env['account.asset.asset'].browse(active_ids)
        res = super(FixedAssetDispose, self).default_get(fields)

        for asset in assets:
            if asset.category_id and  asset.category_id.account_loss_id:
                account_loss_id =  asset.category_id.account_loss_id.id or  asset.category_id.account_profit_id.id or False
                res.update({
                    'asset_id': asset.id,
                    'loss_acc_id': account_loss_id,
                    
                    })
        return res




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
                date_stop = fields.Date.from_string(date)
                date_start = fields.Date.from_string(assets.date_actual_start)


                # date_start = (datetime.strptime(assets.date_actual_start, "%Y-%m-%d"))
                # date_stop = (datetime.strptime(date,"%Y-%m-%d"))
                # # # # # num_of_day = (date_stop - date_start).days +1
                num_of_day = (date_stop - date_start).days
                depr_per_day = asset_month_line_id.amount/asset_month_line_id.num_of_day
                depr = (depr_per_day*num_of_day)
                amount_depr_accum = round(depr + assets.balance_begin,2)
                remaining_value = round(assets.price_computed - amount_depr_accum,2)
        self.amount_per_day = amount_depr_accum
        self.remaining_value = remaining_value


    @api.depends('asset_id','date')
    def _compute_gain_loss_accum(self):
        self.amount_gain_loss = round(self.amount_per_day-self.asset_id.price_computed,2)
    #fields


    asset_id = fields.Many2one("account.asset.asset",string= "Asset", readonly=True)
    date = fields.Date("Date", copy=False, index=True, default=fields.Date.context_today, required=True)
    loss_acc_id = fields.Many2one("account.account", "Loss Account", required=True)
    amount_per_day = fields.Float("Depr. Amount",compute ="get_amount_depr_accum")
    remaining_value = fields.Float(string="Next Period Depreciation",compute ="get_amount_depr_accum")
    amount_gain_loss = fields.Float(string="Gain/Loss Amount",compute="_compute_gain_loss_accum")



    def get_last_date(self, assets, date):
        # dispose_date = datetime.strptime(date,"%Y-%m-%d")
        dispose_date = fields.Date.from_string(date)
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


    def btn_dispose(self):
        asset_month_line_obj = self.env['account.asset.depreciation.line']
        for wiz in self:
            asset = wiz.asset_id
            date = wiz.date
            # dispose_date = datetime.strptime(wiz.date,"%Y-%m-%d")  #V11

            from datetime import datetime, timedelta
    
            d = date - timedelta(days=1)
           
            dispose_date = fields.Date.from_string(d)

            

            end_month = calendar.monthrange(dispose_date.year,dispose_date.month)

            # # # # # check_last_date = wiz.get_last_date(asset,date)

            # # # # # if check_last_date == 0:
            # # # # #     raise UserError(_('You should create depreciation entires last month'))

            move_id = False

            asset_month_line_id = asset_month_line_obj.search(
                                            [ ('asset_id','=',wiz.asset_id.id)
                                            , ('compute_type','=','accounting')
                                            , ('date_from','<=',date)
                                            , ('date_to','>=',date)])

            # if not asset.acc_periods:
            #     move_id = self.create_account_move(asset,date)
            #     return True
                


            if dispose_date.day != end_month[1] and len(asset.acc_periods) >  0: ###not end month-
                move_id = self.create_account_move(asset,date)
                asset_month_line_id.update({'move_id':move_id})
                # je_over_month = self.check_over_je(asset,date)
                wiz.move_line_get_asset()
            else:
                je_current_month = self.check_je_current(asset,date)
                wiz.move_line_get_asset()

            # Update move_id to asset
            # asset_month_line_id = asset_month_line_obj.search(
            #                                 [ ('asset_id','=',wiz.asset_id.id)
            #                                 , ('compute_type','=','accounting')
            #                                 , ('date_from','<=',date)
            #                                 , ('date_to','>=',date)])
        return True


    def get_amount_depr_accum_2(self, assets, date):
        amount_depr_accum = 0.0
        asset_month_line_obj = self.env['account.asset.depreciation.line']

        asset_month_line_id = asset_month_line_obj.search(
                                        [ ('asset_id','=',assets.id)
                                        , ('compute_type','=','accounting')
                                        , ('date_from','<=',date)
                                        , ('date_to','>=',date)])

        if asset_month_line_id:
            # date_start = (datetime.strptime(asset_month_line_id.date_from, "%Y-%m-%d"))
            date_start = fields.Date.from_string(asset_month_line_id.date_from)
            date_stop = fields.Date.from_string(date)
            
            # date_stop = (datetime.strptime(date,"%Y-%m-%d"))
            # num_of_day = (date_stop - date_start).days +1
            num_of_day = (date_stop - date_start).days 
            depr_per_day = asset_month_line_id.amount/asset_month_line_id.num_of_day
            depr = (depr_per_day*num_of_day)
            amount_depr_accum = round(depr,2)
        else: 
            amount_depr_accum =  assets.value

        return amount_depr_accum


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

  
    def create_account_move(self,asset,date):
        lines=[]

        # Get current period
        journal_id = asset.category_id.journal_id
        # ds = datetime.strptime(date, "%Y-%m-%d")
        ds = fields.Date.from_string(date)
        
        date_name = ("Depreciation Record %s") % str(ds.month) + '/' + str(ds.year)
        period_id = str(ds.month) + '/' + str(ds.year)
        vals={
            "journal_id": journal_id.id,
            # "period_id": period_id,
            "date": date,
            "line_ids": [],
            "ref": date_name,
            "origin": asset.number,
            "state":'draft',
            "type":'entry',
        }

        # Get amount
        #num_of_day = datetime.datetime.now().day
        # num_of_day = datetime.strptime(date, "%Y-%m-%d").date().day
        num_of_day = fields.Date.from_string(date).day
        depr_per_day = asset.depr_per_day
        depr = depr_per_day*num_of_day
        amt = self.get_amount_depr_accum_2(asset,date)

        #Debit
        categ = asset.category_id
        line_vals={
            "account_id": categ.account_depreciation_expense_id.id or False,
            "debit": amt,
            "credit": 0.0,
            #"department_id": obj.department_id.id,
            "analytic_account_id": asset.account_analytic_id.id,
            "date": date,
            "ref":'',
            "name": date_name,

            'department_id': asset.department_id.id or False,
            'branch_id': asset.branch_id.id or False,
            'project_id': asset.project_id.id or False,     
        }
        vals['line_ids'].append((0, 0, line_vals))
        #credit
        line_vals={
            "account_id": categ.account_depreciation_id.id or False,
            "debit": 0.0,
            "credit": amt,
            #"department_id": obj.department_id.id,
            "analytic_account_id": asset.account_analytic_id.id,
            "date": date,
            "ref":'',
            "name": date_name,

            'department_id': asset.department_id.id or False,
            'branch_id': asset.branch_id.id or False,
            'project_id': asset.project_id.id or False,
        }
        vals['line_ids'].append((0, 0, line_vals))

        move_id=self.env["account.move"].create(vals)
        return move_id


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
            net_amt = diff = 0.0
            amount_purchase = 0.0
            for asset in self.asset_id:
                amount_depr_accum = self.amount_per_day
                # amount_purchase = asset.price_computed
                amount_purchase = asset.value 
                salvage = asset.salvage_value 
                amount_dispose =  round(amount_purchase  - amount_depr_accum,2)

                diff =  round(amount_purchase - amount_depr_accum,2)

                categ = asset.category_id
                if len(asset.acc_periods) == 0:
                    amount_purchase = asset.value
                    amount_dispose = salvage
                    amount_depr_accum = asset.value




                vals={
                    "name": account_name,
                    "ref":  _("Account Depr") + asset.name,
                    "journal_id": asset.category_id.journal_id.id,
                    "date": ctx,
                    'company_id':asset.company_id.id,
                    'state':'draft',
                    'line_ids': [],
                }

                line_vals={
                    'account_id': asset.fixed_asset_account_id.id or categ.account_asset_id.id or False,
                    'name': _("Asset ") + asset.name,
                    'credit': amount_purchase,
                    'debit':0.0,
                    "date": ctx,
                    'analytic_account_id':False,

                    'department_id': asset.department_id.id or False,
                    'branch_id': asset.branch_id.id or False,
                    'project_id': asset.project_id.id or False,
                }
                vals['line_ids'].append((0, 0, line_vals))

                if amount_depr_accum   >= amount_purchase : #Dispose Ending
                    line_vals={
                        'name': _("Account Depr") + asset.name,
                        'debit': amount_depr_accum - salvage,
                        'credit':0.0,
                        "date": ctx,
                        'account_id': asset.accum_dep_account_id.id or categ.account_depreciation_id.id or False,
                        'analytic_account_id':asset.account_analytic_id.id,

                        'department_id': asset.department_id.id or False,
                        'branch_id': asset.branch_id.id or False,
                        'project_id': asset.project_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, line_vals))

                    if salvage > 0:

                        line_vals={
                            'name': _("Account Depr") + asset.name,
                            'debit': salvage,
                            'credit':0.0,
                            "date": ctx,
                            'account_id': self.loss_acc_id.id,
                            'analytic_account_id':asset.account_analytic_id.id,

                            'department_id': asset.department_id.id or False,
                            'branch_id': asset.branch_id.id or False,
                            'project_id': asset.project_id.id or False,

                        }
                        vals['line_ids'].append((0, 0, line_vals))


                elif amount_dispose > 0   : #Not Ending
                    line_vals={
                        'name': _("Account Depr") + asset.name,
                        'debit': amount_depr_accum,
                        'credit':0.0,
                        "date": ctx,
                        'account_id': asset.accum_dep_account_id.id or categ.account_depreciation_id.id or False,
                        'analytic_account_id':asset.account_analytic_id.id,

                        'department_id': asset.department_id.id or False,
                        'branch_id': asset.branch_id.id or False,
                        'project_id': asset.project_id.id or False,
                    }
                    vals['line_ids'].append((0, 0, line_vals))

                    line_vals={
                        'name': _("Account Depr") + asset.name,
                        'debit': amount_dispose,
                        'credit':0.0,
                        "date": ctx,
                        'account_id': self.loss_acc_id.id,
                        'analytic_account_id':asset.account_analytic_id.id,
                        'department_id': asset.department_id.id or False,
                        'branch_id': asset.branch_id.id or False,
                        'project_id': asset.project_id.id or False,

                    }
                    vals['line_ids'].append((0, 0, line_vals))

                else:
                    raise UserError(_('ไม่รองรับเคสนี้ ติดต่อ Dev Admin'))



            move_id=self.env["account.move"].create(vals)
            asset.update({"move_id_dispose": move_id.id,
                          "state": 'dispose',
                          "date_dispose": ctx,
                  })

        return True

