/** @odoo-module **/
import { KanbanRecord } from "@web/views/kanban/kanban_record";
import {patch} from "@web/core/utils/patch";


patch(KanbanRecord.prototype, {
    async onGlobalClick(ev) {
        super.onGlobalClick(ev)
        var split_view_enabled = $('body').hasClass('tree_form_split_view')
        if ((split_view_enabled)) {
            $('.oe_kanban_global_click').removeClass('active')
            $(this.rootRef.el.firstElementChild).addClass('active');
        }
    }
});