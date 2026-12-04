import Storage from '../../../core/storage/storage'
import Activity from '../../activity/activity'
import Empty from '../empty'
import Lang from '../../../core/lang'

export default {
    onEmpty: function(status){
        let params = this.params.empty || {}
        params.buttons = params.buttons || []

        if(status?.offline){
            params = {...params,
                title: Lang.translate('offline_empty_title'),
                descr: Lang.translate('offline_empty_descr'),
                buttons: params.buttons.slice()
            }
        }

        if(!status?.offline && this.object.source == 'tmdb' && params.cub_button){
            params.buttons.push({
                title: Lang.translate('change_source_on_cub'),
                onEnter: ()=>{
                    Storage.set('source','cub')

                    Activity.replace({source: 'cub'})
                }
            })
        }

        this.empty_class = new Empty(params)

        if(params.info_button) this.empty_class.addInfoButton(params.info_button)

        this.scroll.append(this.empty_class.render(true))

        this.start = this.empty_class.start.bind(this.empty_class)
    }
}