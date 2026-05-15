/** @odoo-module **/

import {SplitviewContainer} from "@rmt_advance_list_form/js/split_view/split_view_container";
import {beforeSplitViewOpen, clearSplitViewOpen} from "@rmt_advance_list_form/js/split_view/split_view_components";

import { KanbanRenderer } from "@web/views/kanban/kanban_renderer";
import {patch} from "@web/core/utils/patch";
import { useChildSubEnv, useState, onWillDestroy } from "@odoo/owl";


patch(KanbanRenderer.prototype, {
    setup() {
        super.setup();
        this.SplitViewForm = useState({
            show: false,
            id: 0,
        })
        const formViewId = this.getFormViewId()
        useChildSubEnv({
            config: {
                ...this.env.config,
                isX2Many: this.isX2Many,
                views: [[formViewId, 'form']],
                close: this.closeSplitViewForm.bind(this),
            },
        });
        const callback = this.kanbanClicked.bind(this)
        this.env.bus.addEventListener('kanban-clicked', callback);
        onWillDestroy(() => {
            this.env.bus.removeEventListener('kanban-clicked', callback)
            window['kanban-click-last-call'] = null
        });
    },
    async kanbanClicked(data) {
        let id = `${data.detail.resModel}.${data.detail.id}`
        if (window['kanban-click-last-call'] != id) {
            window['kanban-click-last-call'] = id
            await this.onCellClicked(data.detail);
        }
    },
    getFormViewId() {
        return this.env.config.views.find(view=>view[1] === 'form')?.[0] || false
    },
    getSplitviewContainerProps() {
        const resIds = this.props.list.records.map((record)=>record.resId);
        const props = {
            context: {
                ...this.SplitViewFormRecord.context,
            },
            record: this.SplitViewFormRecord,
            resModel: this.props.list.resModel,
            resId: this.SplitViewForm.id,
            resIds: resIds,
            onUpdate: () => {
                this.SplitViewFormRecord.load();
            }
        }
        const viewId = this.getFormViewId()
        if (viewId) {
            props.viewId = viewId
        }
        return props
    },
    async callbeforeSplitViewOpen() {
        return await Promise.all(beforeSplitViewOpen.map(func=>func()))
    },
    async onCellClicked(record) {
        if (record.resId && this.SplitViewForm.id !== record.resId && !this.props.archInfo.editable) {
            await this.callbeforeSplitViewOpen();
            this.SplitViewForm.id = record.resId;
            this.SplitViewForm.show = true;
            this.SplitViewFormRecord = record;
        }
    },
    async closeSplitViewForm() {
        await this.callbeforeSplitViewOpen();
        clearSplitViewOpen()
        this.SplitViewForm.show = false;
        this.SplitViewForm.id = false;
        $('.tree_form_split > .o_view_controller > .o_content > .rmt_list_view > #separator').remove()
        $('.o_action_manager.tree_form_split').removeClass('tree_form_split')
        $('.rmt_list_view').attr('style', '')
        $('.o_list_table .o_data_row').removeClass('side-selected')
        $('nav.o_cp_switch_buttons.d-print-none.d-none.d-xl-inline-flex.btn-group').attr('style', 'display: block !important')

    },
});

KanbanRenderer.components = {
    ...KanbanRenderer.components,
    SplitviewContainer,
};