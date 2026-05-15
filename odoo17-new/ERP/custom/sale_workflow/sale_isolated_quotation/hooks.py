# © 2024 Ecosoft (ecosoft.co.th).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

import logging
from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)

ACTIONS = (
    "sale.action_quotations_with_onboarding",
    "sale.action_orders",
)

def post_init_hook(env):
    """
    Update old records and configuration.
    Note: In Odoo 17, 'env' is passed directly if defined in manifest.
    """
    # 1. Update existing Sale Orders
    _logger.info("Updating existing sale orders for isolated sequence...")
    env.cr.execute(
        """
        UPDATE sale_order
        SET order_sequence = true
        WHERE state NOT IN ('draft', 'cancel')
        """
    )
    
    # 2. Update Company Settings
    # ใช้ 'res.company' (มีจุด) ตามมาตรฐาน Odoo
    company_model = env['res.company']
    if 'keep_name_so' in company_model._fields:
        _logger.info("Setting keep_name_so to True in res.company...")
        env.cr.execute(
            """
            UPDATE res_company
            SET keep_name_so = true
            WHERE keep_name_so = false
            """
        )

def uninstall_hook(env):
    """Restore sale.order actions to Odoo standard."""
    _logger.info("Cleaning up isolated quotation settings...")
    
    for action_xmlid in ACTIONS:
        # ใช้ raise_if_not_found=False เพื่อป้องกันกรณีลบโมดูลที่เกี่ยวข้องไปก่อนหน้า
        action = env.ref(action_xmlid, raise_if_not_found=False)
        if not action:
            continue

        # จัดการ Context
        ctx = _safe_eval_data(action.context)
        _cleanup_ctx(ctx)

        # จัดการ Domain
        dom = _safe_eval_data(action.domain or "[]")
        if isinstance(dom, list):
            dom = [item for item in dom if isinstance(item, (list, tuple)) and item[0] != "order_sequence"]
        
        # คืนค่ามาตรฐาน (Standard Odoo 17 logic)
        if action_xmlid == "sale.action_orders":
            if ("state", "not in", ("draft", "sent", "cancel")) not in dom:
                dom.append(("state", "not in", ("draft", "sent", "cancel")))
        else:
            ctx["search_default_my_quotation"] = 1

        action.write({
            "context": str(ctx),
            "domain": str(dom)
        })

def _safe_eval_data(data):
    """Helper to safely evaluate strings into python objects."""
    if isinstance(data, str):
        try:
            # ใช้ eval พื้นฐานหรือ safe_eval ของ odoo (ถ้า import)
            return eval(data) if data.strip() else {}
        except Exception:
            return {} if data.strip().startswith('{') else []
    return data or {}

def _cleanup_ctx(ctx):
    """Remove custom keys from context dictionary."""
    if not isinstance(ctx, dict):
        return
    ctx.pop("order_sequence", None)
    ctx.pop("default_order_sequence", None)