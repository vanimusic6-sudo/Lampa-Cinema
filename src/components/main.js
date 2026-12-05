import Api from '../core/api/api'
import Main from '../interaction/items/main'
import Background from '../interaction/background'
import Utils from '../utils/utils'
import Router from '../core/router'
import Offline from '../core/offline'
import Activity from '../interaction/activity/activity'
import Controller from '../core/controller'
import Lang from '../core/lang'
import {featureRows, decorateFeature} from './cinema-feature'

/**
 * Компонент главной страницы
 * @param {object} object - Параметры компонента
 * @return {object} - Экземпляр компонента
 */
function component(object){
    let comp = Utils.createInstance(Main, object)
    let next = null

    function resumePrefetch(){
        if(!document.hidden&&!comp.destroyed&&comp.cinemaInitialRows)comp.emit('cinemaFill')
    }

    function reconnect(){
        const controller = Controller.enabled().name
        if(!Offline.active() && Activity.active() === object && ['content', 'items_line'].indexOf(controller) >= 0){
            window.removeEventListener('online', reconnect)
            Activity.replace()
        }
    }

    comp.use({
        onCreate: function(){
            if(Offline.active()) window.addEventListener('online', reconnect)

            this.html.classList.add('cinema-home')
            let nextCall = Api.main(object, rows => {
                this.build(window.CinemaNative?rows:featureRows(rows))
                if(window.CinemaNative)Promise.resolve().then(()=>{if(!this.destroyed)this.emit('cinemaFill')})
            }, status=>{this.cinemaEnded=!!(status&&status.end);this.cinemaPageError=!this.cinemaEnded;this.empty(status)})

            if(typeof nextCall == 'function'){
                next = nextCall
                if(window.CinemaNative&&!Offline.active()){
                    this.cinemaInitialRows=4
                    document.addEventListener('visibilitychange',resumePrefetch)
                }
            }else this.cinemaEnded=true
        },
        onNext: function(resolve, reject){
            if(next){
                next(resolve.bind(this), status=>reject.call(this,status===undefined?{end:true}:status))
            }
            else reject.call(this)
        },
        onDestroy: function(){
            window.removeEventListener('online', reconnect)
            document.removeEventListener('visibilitychange',resumePrefetch)
            if(next&&typeof next.cancel==='function')next.cancel()
        },
        onInstance: function(item, data){
            const featured = data.params && data.params.type === 'cinema-feature'
            item.use({
                onMore: Router.call.bind(Router, 'category_full', data),
                onInstance: function(card, data){
                    if(featured) decorateFeature(card, data, Api.img(data.backdrop_path, 'w780'), Lang.translate('more'), Lang.translate('title_now_watch'))
                    card.use({
                        onEnter: Router.call.bind(Router, 'full', data),
                        onFocus: function(){
                            Background.change(Utils.cardImgBackground(data))
                        }
                    })
                }
            })
        }
    })

    return comp
}

export default component