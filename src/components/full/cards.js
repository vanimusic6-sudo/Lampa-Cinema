import Utils from '../../utils/utils'
import Line from '../../interaction/items/line/line'
import LineModule from '../../interaction/items/line/module/module'
import Router from '../../core/router'


function Cards(data){
    let comp = Utils.createInstance(Line, data, {
        module: data.url && data.total_pages>1 ? LineModule.MASK.base : LineModule.toggle(LineModule.MASK.base, 'More'),
    })

    comp.use({
        onMore: function(){
            // The stock full-card endpoint may supply only one page. Expose its actual next route if present.
            if(data.url && data.total_pages>1) Router.call('category_full', {url:data.url,title:data.title,source:data.source||Lampa.Storage.field('source'),page:1})
        },
        onInstance: function(item, data){
            item.use({
                onEnter: Router.call.bind(Router, 'full', data)
            })
        }
    })

    return comp
}

export default Cards