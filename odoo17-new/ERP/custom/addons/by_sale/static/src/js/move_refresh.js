/** @odoo-module **/

import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";

export class MoveRefresh extends Component {
    async reloadView(ev) {
        await this.env.services.action.doAction({
            type: 'ir.actions.act_window',
            res_model: 'account.move',
            views: [[false, 'form']],
            target: 'current',
            res_id: this.props.record.id,
        });
    }
}

registry.category("views").add("move_refresh", MoveRefresh);