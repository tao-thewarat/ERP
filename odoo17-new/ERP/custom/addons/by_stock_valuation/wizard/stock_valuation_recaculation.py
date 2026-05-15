from datetime import timedelta

from reportlab.platypus.tableofcontents import delta

from odoo import fields, models


class StockValuationRecalculation(models.TransientModel):
    _name = 'stock.valuation.recalculation'
    _description = 'Stock Valuation Recalculation'

    recal_datetime = fields.Datetime(
        string='Recalculation at Date',
        default=fields.Datetime.now,
    )

    def _get_recal_data(self, date):
        self._cr.execute('''
            SELECT
                CONCAT(layer.product_id, ',', layer.company_id) AS product_key,
                (
                    SELECT
                        json_build_object(
                            'accum_onhand', previous_layer.accum_onhand,
                            'accum_value', previous_layer.accum_value,
                            'avg_cost', previous_layer.avg_cost
                        )
                    FROM stock_valuation_layer AS previous_layer
                    WHERE
                        layer.product_id = previous_layer.product_id
                        and layer.company_id = previous_layer.company_id
                        and previous_layer.create_date <= %(date)s
                    ORDER BY previous_layer.create_date DESC, id DESC
                    LIMIT 1
                ) AS previous,
                json_agg(
                    json_build_object(
                        'id', layer.id,
                        'quantity', layer.quantity,
                        'value', layer.value,
                        'picking_code', spt.code,
                        'create_date', layer.create_date,
                        'move_lines', ml.move_lines
                    )
                    ORDER BY layer.create_date ASC, layer.id ASC
                ) AS product_data
            FROM stock_valuation_layer AS layer
            LEFT JOIN (
                SELECT
                    move_line.move_id,
                    json_agg(
                        json_build_object(
                            'id', move_line.id,
                            'balance', move_line.balance
                        )
                    ) AS move_lines
                FROM account_move_line AS move_line
                GROUP BY move_line.move_id
            ) AS ml ON ml.move_id = layer.account_move_id
            LEFT JOIN stock_move sm ON sm.id = layer.stock_move_id
            LEFT JOIN stock_picking pk ON pk.id = sm.picking_id
            LEFT JOIN stock_picking_type spt ON spt.id = pk.picking_type_id
            WHERE layer.create_date > %(date)s
            GROUP BY layer.product_id, layer.company_id
        ''', {'date': date})
        return self.env.cr.fetchall()

    def action_recalculate(self):

        for product_key, previous, product_data in self._get_recal_data(self.recal_datetime):
            product_id = int(product_key.split(',')[0])
            previous_cost = 0.0
            accum_onhand = 0.0
            accum_value = 0.0

            if previous:
                previous_cost = previous['avg_cost'] or 0
                accum_onhand = previous['accum_onhand'] or 0
                accum_value = previous['accum_value'] or 0

            for layer in product_data:
                accum_onhand += layer['quantity']
                accum_value += layer['value']
                value_to_update = {}

                if layer['picking_code'] == 'incoming':
                    previous_cost = accum_value / (accum_onhand if accum_onhand else 1)
                else:
                    value = layer['quantity'] * previous_cost
                    value_to_update.update({
                        'unit_cost': previous_cost,
                        'value': value,
                    })

                    for line in layer['move_lines'] or []:
                        sign = -1 if line['balance'] < 0 else 1
                        new_balance = sign * abs(value)

                        self.env['account.move.line'].browse(int(line['id'])).with_context(
                            check_move_validity=False).remove_move_reconcile()

                        self.env['account.move.line'].browse(int(line['id'])).with_context(
                            check_move_validity=False).write({'balance': new_balance})


                value_to_update.update({
                    'accum_onhand': accum_onhand,
                    'accum_value': accum_value,
                    'avg_cost': previous_cost,
                })

                self.env['stock.valuation.layer'].browse(
                    int(layer['id'])
                ).write(value_to_update)

            self.env['product.product'].browse(product_id).write({
                'standard_price': previous_cost
            })
