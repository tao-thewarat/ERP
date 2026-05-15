/** @odoo-module **/

import {SplitviewContainer} from "@rmt_advance_list_form/js/split_view/split_view_container";
import {beforeSplitViewOpen, clearSplitViewOpen} from "@rmt_advance_list_form/js/split_view/split_view_components";

import { ListRenderer } from "@web/views/list/list_renderer";
import {patch} from "@web/core/utils/patch";
import { useChildSubEnv, useState } from "@odoo/owl";

patch(ListRenderer.prototype, {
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

        // Modification by Backyard, for open the related approval document from
        // My Approval List.
        if (props.resModel === 'approval.list') {
            const target_model = props.record.data.doc_model;
            const target_id = props.record.data.doc_id;
            
            if (target_model) {
                props.resModel = target_model;
            }

            if (target_id) {
                props.resId = target_id;
                props.resIds = [target_id];
            }
        }

        return props
    },
    async callbeforeSplitViewOpen() {
        return await Promise.all(beforeSplitViewOpen.map(func=>func()))
    },
    async onCellClicked(record, column, ev) {

        // Modification by Backyard, if the user chooses a different target model,
        // we will close the split view and let them select a record again.
        // This prevent a buggy javascript error of this module!
        if (this.prevOpenedModel && this.prevOpenedModel != record.data.doc_model)
        {
            await this.closeSplitViewForm();
            this.prevOpenedModel = null;
            $('.o_data_row').removeClass('active');
            return;
        }

        var split_view_enabled = $('body').hasClass('tree_form_split_view')
        if ((!this.isX2Many && !split_view_enabled) || (this.isX2Many && !this.props.archInfo.splitView) || (this.props.archInfo.editable)) {
            super.onCellClicked(record, column, ev);
            return;
        }
        if (ev.target.special_click) {
            return;
        }
        if (record.resId && this.SplitViewForm.id !== record.resId && !this.props.archInfo.editable) {
            await this.callbeforeSplitViewOpen();

            // Modification by Backyard, to keep the previous opened model.
            this.prevOpenedModel = record.data.doc_model;

            this.SplitViewForm.id = record.resId;
            this.SplitViewForm.show = true;
            this.SplitViewFormRecord = record;

            const recordId = record.id;
            const row = this.tableRef.el.querySelector(`tr[data-id=${recordId}]`);
            $('.o_data_row').removeClass('active');
            $(row).addClass('active');
        }
    },
    async closeSplitViewForm(args) {
        if (!args || !args.fromUnmount) {
            await this.callbeforeSplitViewOpen();
        }
        clearSplitViewOpen();
        this.SplitViewForm.show = false;
        this.SplitViewForm.id = false;
        $('.tree_form_split > .o_view_controller > .o_content > .rmt_list_view > #separator').remove()
        $('.o_action_manager.tree_form_split').removeClass('tree_form_split')
        $('.rmt_list_view').attr('style', '')
        $('.o_list_table .o_data_row').removeClass('side-selected')
        $('nav.o_cp_switch_buttons.d-print-none.d-none.d-xl-inline-flex.btn-group').attr('style', 'display: block !important')
    },
});

ListRenderer.components = {
    ...ListRenderer.components,
    SplitviewContainer,
};