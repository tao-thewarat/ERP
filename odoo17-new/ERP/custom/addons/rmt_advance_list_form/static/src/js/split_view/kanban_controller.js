/** @odoo-module **/
import { KanbanController } from "@web/views/kanban/kanban_controller";
import {patch} from "@web/core/utils/patch";


patch(KanbanController.prototype, {
    openRecord(record, mode) {
        var split_view_enabled = $('body').hasClass('tree_form_split_view')
        if ((!split_view_enabled)) {
            super.openRecord(record, mode)
            return;
        }
        console.log('open record');
        this.env.bus.trigger('kanban-clicked', record);
    }
});