import base64
from odoo import http
from odoo.http import request, content_disposition


class PurchaseOrderController(http.Controller):
    @http.route('/purchase_order/download/<int:attachment_id>', type='http', auth='user')
    def download_purchase_order(self, attachment_id, **kwargs):
        attachment = request.env['ir.attachment'].browse(attachment_id)
        if not attachment.exists():
            return request.not_found()

        return request.make_response(
            base64.b64decode(attachment.datas),
            headers=[
                ('Content-Disposition', content_disposition(attachment.name)),
                ('Content-Type', attachment.mimetype),
            ],
        )
