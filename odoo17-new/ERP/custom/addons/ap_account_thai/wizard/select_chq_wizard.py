# -*- coding: utf-8 -*-

from odoo import models, fields, api , _


class SelectChequeMove(models.TransientModel):

    _name = 'select.cheque.move'

    cheque_ids = fields.Many2many('account.cheque', string='Cheques' ,domain=[('state','=','H'),('type' ,'=' ,'in'),('move_id' ,'!=' , False)])


    

    def select_cheques(self):

        move = self.env['account.cheque.move'].browse(self._context.get('active_id', False))

        for cheque in self.cheque_ids:
            vals = {'cheque_id': cheque.id,'cheque_move_id': move.id}
            self.env['account.cheque.move.line'].create(vals)



class SelectChequeMovePost(models.TransientModel):
    
    _name = 'select.cheque.move.post'


    # @api.model
    # def default_get(self, fields):
    #     move = self.env['account.cheque.move'].browse(self._context.get('active_id', False))
    #     domain = []
    #     if move.type == 'PP':
    #         domain += [('type', '=', 'out'),('state','=','H')]
    #     else:
    #         domain += [('type', '=', 'in'),('state','=','P')]


    #     res = super(SelectChequeMovePost, self).default_get(fields)
    #     cheques = self.env['account.cheque'].search(domain)
    #     cheque_ids = [x.id for x in cheques]
    #     if 'cheque_ids' in fields:
    #         res.update({'cheque_ids': cheque_ids})
    #     return res



    cheque_ids = fields.Many2many('account.cheque', string='Cheques' ,domain=[('type', '=', 'in'),('state','=','H')] )
    # cheque_ids_out = fields.Many2many('account.cheque', string='Cheques' ,domain=[('type', '=', 'out'),('state','=','H')] )

    cheque_ids_out = fields.Many2many('account.cheque', 'account_cheque_out_rel',
        'cheque_id', 'move_id', string='Cheques Out', domain=[('type', '=', 'out'),('state','=','H')] )
    type = fields.Char()


    def select_cheques(self):

        move = self.env['account.cheque.move'].browse(self._context.get('active_id', False))
        if move.type == 'PP':
            for cheque in self.cheque_ids_out:
                vals = {'cheque_id': cheque.id,'cheque_move_id': move.id}
                self.env['account.cheque.move.line'].create(vals)
        else:
            for cheque in self.cheque_ids:
                vals = {'cheque_id': cheque.id,'cheque_move_id': move.id}
                self.env['account.cheque.move.line'].create(vals)

