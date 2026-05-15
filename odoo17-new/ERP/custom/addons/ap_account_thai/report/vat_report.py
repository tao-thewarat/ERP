# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
import logging
from datetime import timedelta
from odoo import api, fields, models, tools, _
from operator import itemgetter
import pytz
import time

_logger = logging.getLogger(__name__)


class vat_report(models.AbstractModel):

    _name = 'report.ac_account_thai.vat_report'

    @api.model
    def get_details(self, data):
        rec = []
        date_from = data['date_from']
        date_to = data['date_to']
        tax_type = data['tax_type']
        target_move = data['target_move']
        suspend_type = data['suspend_type']
        tax = data['tax_id']
        branch_id = data['branch_id']
        sum_base = sum_amount = 0.0
        company = data['company_id']
        count = 1

        sql = " SELECT tl.date,\
                       tl.ref,\
                       tl.partner_id,\
                       tl.branch_id,\
                       tl.base,\
                       tl.tax_id,\
                       tl.amount,\
                       tl.state,\
                       m.name\
                FROM account_tax_line tl,\
                     account_move m,\
                     account_tax t,\
                     account_tax_group g\
                WHERE tl.move_id = m.id\
                  AND tl.tax_id = t.id\
                  AND t.tax_group_id = g.id\
                  AND g.tax_type = 'vat'\
                  AND t.type_tax_use = 'purchase' " 

        if date_from and date_to:
            sql += " and tl.date >= '%s' and tl.date <= '%s' "%(date_from,date_to)

        if target_move == 'all':
            sql += " and m.state in ('draft','posted') "
        elif target_move == 'draft':
            sql += " and m.state = 'draft' "
        else:
            sql += " and m.state = 'posted' "

        if suspend_type == 'suspend':
            sql += " and amortized_tax_id is not null "
        elif suspend_type == 'no_suspend':
            sql += " and amortized_tax_id is null "

        if tax:
            sql += " and tax_id = %s  "%(tax[0])
        if branch_id:
            sql += " and tl.branch_id = %s  "%(branch_id[0])



        self.env.cr.execute(sql+"order by tl.date,tl.ref")
        res = self.env.cr.fetchall()

        for date , ref , partner_id ,branch_id , base , tax_id , amount , state , move_name in res:

            pn_obj = self.env['res.partner'].browse(partner_id)
            base_amount = base
            if state == 'canceled':
                if tax_type == 'sale':
                    base = 0.0
                    amount = 0.0
                else:
                    continue

            rec.append({
                    'no': count,
                    'date': date or False,
                    'ref': ref or '',
                    'partner_id': pn_obj and pn_obj.name or False,
                    'branch_id': branch_id and branch_id or False,
                    'partner_tin': pn_obj and pn_obj.tin or False,
                    'partner_branch': pn_obj and pn_obj.branch_ref or False,
                    'base': base,
                    'amount': amount,
                    'move_name': move_name,
                })

            count += 1


            sum_base += base
            sum_amount += amount


        get = itemgetter('no','date','ref')
        rec.sort(key = get)
        month = time.strptime(date_from, '%Y-%m-%d').tm_mon
        year = time.strptime(date_from, '%Y-%m-%d').tm_year
        month_name = ''
        if month == 1:
            month_name = 'มกราคม'
        elif month == 2:
            month_name = 'กุมภาพันธ์'
        elif month == 3:
            month_name = 'มีนาคม'
        elif month == 4:
            month_name = 'เมษายน'
        elif month == 5:
            month_name = 'พฤษภาคม'
        elif month == 6:
            month_name = 'มิถุนายน'
        elif month == 7:
            month_name = 'กรกฎาคม'
        elif month == 8:
            month_name = 'สิงหาคม'
        elif month == 9:
            month_name = 'กันยายน'
        elif month == 10:
            month_name = 'ตุลาคม'
        elif month == 11:
            month_name = 'พฤศจิกายน'
        elif month == 12:
            month_name = 'ธันวาคม'

        vat_name = ''
        if tax_type == 'purchase':
            vat_name += 'ภาษีซื้อ'
        else:
            vat_name += 'ภาษีขาย'
        if suspend_type == 'suspend':
            vat_name += ' (Suspend)'


        company_obj = self.env['res.company'].browse(company[0])
        company_branch = company_obj.partner_id.branch_ref
        if branch_id:
            branch_obj = self.env['res.branch'].browse(branch_id)
            company_branch = branch_obj.code



        data.update({'sum_base': sum_base,
                     'sum_amount': sum_amount,
                     'month_year': month_name+' '+str(year+543),
                     'company_name': company_obj.partner_id.name,
                     'company_branch': company_branch and company_branch or '',
                     'company_tin': company_obj.partner_id.tin,
                     'company_address': (company_obj.partner_id.street and company_obj.partner_id.street+' ' or '')+(company_obj.partner_id.street2 and company_obj.partner_id.street2+' ' or '') + (company_obj.partner_id.city and company_obj.partner_id.city+' ' or '') + (company_obj.partner_id.state_id and company_obj.partner_id.state_id.name + ' ' or '') + (company_obj.partner_id.zip and company_obj.partner_id.zip or ''),
                     'vat_name': vat_name,
                     'tax_type': tax_type,
                     'branch_id': branch_id and branch_obj.name or '',
                     })
        return {
            'data' : data,
            'lines': rec,

        }

    @api.multi
    def get_report_values(self, docids, data=None):
        data = dict(data or {})
        data.update(self.get_details(data['form']))
        return data
