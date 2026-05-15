# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import _, api, models

class MailMail(models.Model):
    _inherit = 'mail.mail'

    def _postprocess_sent_message(self, success_pids, failure_reason=False, failure_type=None):
        """Perform any post-processing necessary after sending ``mail``
        successfully, including deleting it completely along with its
        attachment if the ``auto_delete`` flag of the mail was set.
        Overridden by subclasses for extra post-processing behaviors.

        :return: True
        """
        notif_mails_ids = [mail.id for mail in self if mail.is_notification]
        if notif_mails_ids:
            notifications = self.env['mail.notification'].search([
                ('notification_type', '=', 'email'),
                ('mail_mail_id', 'in', notif_mails_ids),
                ('notification_status', 'not in', ('sent', 'canceled'))
            ])
            if notifications:
                # find all notification linked to a failure
                failed = self.env['mail.notification']
                if failure_type:
                    failed = notifications.filtered(lambda notif: notif.res_partner_id not in success_pids)
                (notifications - failed).sudo().write({
                    'notification_status': 'sent',
                    'failure_type': '',
                    'failure_reason': '',
                })
                if failed:
                    failed.sudo().write({
                        'notification_status': 'exception',
                        'failure_type': failure_type,
                        'failure_reason': failure_reason,
                    })
                    messages = notifications.mapped('mail_message_id').filtered(lambda m: m.is_thread_message())
                    # TDE TODO: could be great to notify message-based, not notifications-based, to lessen number of notifs
                    messages._notify_message_notification_update()  # notify user that we have a failure
        if not failure_type or failure_type in ['mail_email_invalid', 'mail_email_missing']:  # if we have another error, we want to keep the mail.
            # self.sudo().filtered(lambda mail: mail.auto_delete).unlink()
            pass
        return True

    def send(self, auto_commit=False, raise_exception=False):
        res = super(MailMail, self).send(auto_commit=auto_commit, raise_exception=raise_exception)
        for mail in self:
            if mail.mail_message_id:
                msg = mail.mail_message_id
                if msg.model == 'purchase.order':
                    purchase_order = self.env['purchase.order'].browse(msg.res_id)
                    if purchase_order:
                        resend = self.env.context.get('resend_rfq')
                        rfq_send = self.env.context.get('send_rfq')
                        rfq_state = purchase_order.state == 'draft'
                        old_state = purchase_order.po_send_to_vendor
                        state = purchase_order.state
                        updates = {}

                        if not rfq_state:
                            if mail.state == 'sent':
                                if not rfq_send and old_state == "completed":
                                    updates.update({
                                        'po_send_to_vendor': self.status_flow('resend_po'),
                                    })
                                elif resend and old_state == "completed":
                                    updates.update({
                                        'po_send_to_vendor': self.status_flow('resend_po'),
                                    })
                                elif not resend and old_state in ['none', 'fail'] and old_state != 'resend_po':
                                    updates.update({
                                        'po_send_to_vendor': self.status_flow('sent'),
                                    })
                                elif not resend and old_state != 'resend_po':
                                    updates.update({
                                        'po_send_to_vendor': self.status_flow('sent'),
                                    })
                            elif mail.state == 'exception':
                                updates['po_send_to_vendor'] = self.status_flow('exception')

                            if updates:
                                purchase_order.write(updates)
                                return res
        return res
    
    def status_flow(self, state):
        state_mapping = {
            'in_rfq': 'in_rfq',
            'exception': 'fail',
            'sent': 'completed',
            'resend_po': 'resend_po',
            'printed': 'printed',
            'cancel': 'fail'
        }
        new_state = state_mapping.get(state, 'none')
        return new_state