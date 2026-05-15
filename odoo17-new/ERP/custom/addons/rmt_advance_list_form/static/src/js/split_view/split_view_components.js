/** @odoo-module **/

import {FormStatusIndicator} from '@web/views/form/form_status_indicator/form_status_indicator'
import {WithSearch, SEARCH_KEYS} from '@web/search/with_search/with_search';

SEARCH_KEYS.push('resId')
WithSearch.props.resId = {
    type: [Number, {
        value: null
    }, {
        value: false
    }],
    optional: true
}

export class SplitViewStatusIndicator extends FormStatusIndicator {}

SplitViewStatusIndicator.template = 'rmt_split_view.SplitViewStatusIndicator';

export let beforeSplitViewOpen = []
export function beforeSplitViewOpenchange(func) {
    beforeSplitViewOpen.push(func)
}

export function clearSplitViewOpen() {
    beforeSplitViewOpen.length = 0;
}