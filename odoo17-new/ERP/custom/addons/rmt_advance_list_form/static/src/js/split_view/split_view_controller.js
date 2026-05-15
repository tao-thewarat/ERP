/** @odoo-module **/

import {useService} from '@web/core/utils/hooks';
import {FormController} from '@web/views/form/form_controller';
import {usePager} from "@web/search/pager_hook";
import {SplitViewStatusIndicator} from "@rmt_advance_list_form/js/split_view/split_view_components";
import {beforeSplitViewOpenchange} from "@rmt_advance_list_form/js/split_view/split_view_components";
import {onMounted, onWillUnmount} from '@odoo/owl';

export class SplitViewController extends FormController {
    setup() {
        super.setup();
        this.env.config.viewSwitcherEntries = [];
        this.env.config.pagerProps = null
        this.actionService = useService('action');
        beforeSplitViewOpenchange(this.saveButtonClicked.bind(this))
        usePager(()=>{
            if (!this.model.root.isVirtual) {
                const resIds = this.props.resIds;
                return {
                    offset: resIds.indexOf(this.props.resId),
                    limit: 1,
                    total: resIds.length,
                    onUpdate: ({offset})=>this.onPagerUpdate({
                        offset,
                        resIds
                    }),
                };
            }
            ;
        }
        );
        onMounted(this.onMounted)
        onWillUnmount(this.onWillUnmount);
    }

    onMounted() {
        $('.o_last_breadcrumb_item.active.d-flex.fs-4.min-w-0.align-items-center').attr('style', 'display: none !important')
        $('.o_form_view_container .o_cp_pager.text-nowrap').hide()
        $('nav.o_cp_switch_buttons.d-print-none.d-none.d-xl-inline-flex.btn-group').attr('style', 'display: none !important')
    }

    onWillUnmount() {
        this.env.config.close({
            fromUnmount: true,
        });
    }

    async onPagerUpdate({offset, resIds}) {
        await this.model._askChanges();
        let canProceed = true;
        if (this.model.root.dirty) {
            canProceed = await this.model.root.save({
                stayInEdition: true,
                useSaveErrorDialog: true,
            });
        }
        if (canProceed) {
            return this.model.load({
                resId: resIds[offset]
            });
        }
    }

    async save() {
        const changedFields = await super.save()
        this.props.onUpdate();
        return changedFields;
    }

    getActionMenuItems() {
        const ActionMenuItems = super.getActionMenuItems(...arguments);
        $('.rmt_list_view > .o_list_renderer .o_data_row[resid="' + this.props.resId + '"]').addClass('side-selected')
        return ActionMenuItems;
    }
}
SplitViewController.template = 'rmt_split_view.SplitViewForm';
SplitViewController.components = {
    ...FormController.components,
    SplitViewStatusIndicator,
}

SplitViewController.props = {
    ...FormController.props,
    onUpdate: {
        type: Function,
        optional: true,
    },
}