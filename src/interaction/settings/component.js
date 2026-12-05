import Template from '../../interaction/template'
import Controller from '../../core/controller.js'
import Scroll from '../../interaction/scroll'
import Params from '../settings/params'
import Platform from '../../core/platform.js'
import OfflinePlayer from '../../core/offline_player'
import Api from './api'

function Component(name, component_params = {}){
    let scrl = new Scroll({mask: true, over:true, step: 200})
    let comp = Template.get('settings_'+name)
    let last

    scrl.addSwipeDown(()=>{
        Controller.back()
    })

    /**
     * Обновить скролл
     */
    function updateScroll(){
        comp.find('.selector').unbind('hover:focus').on('hover:focus',(e)=>{
            last = e.target
    
            scrl.update($(e.target),true)
        }).unbind('hover:hover hover:touch').on('hover:hover hover:touch',(e)=>{
            last = e.target
        })
    }

    /**
     * Билдим все события
     */
    function updateScrollPosition(){ if(last) scrl.update(last,true) }

    function buildEvents(){
        const platformOnly = OfflinePlayer.available() ? ':not(.is--offline-player)' : ''

        if(!Platform.is('android')){
            comp.find('.is--android' + platformOnly).remove()
        }
        
        if(!Platform.any()){
            comp.find('.is--player' + platformOnly).remove()
        }

        if(!Platform.is('apple') && !Platform.is('apple_tv') && !Platform.macOS()){
            comp.find('.is--infuse,[data-name="infuse_launch_mode"]').remove()
        }

        if(!Platform.desktop() || Platform.macOS()){
            comp.find('.is--nw').remove()
        }

        if(!(Platform.is('android') || Platform.is('browser') || Platform.is('apple_tv') || Platform.desktop())){
            comp.find('.is--sound').remove()
        }

        if(!Platform.screen('tv')){
            comp.find('.is--tv').remove()
        }

        if(!window.lampa_settings.lang_use) comp.find('[data-name="light_version"]').prev().remove()

        scrl.render().find('.scroll__content').addClass('layer--wheight').data('mheight',$('.settings__head'))
        scrl.render().css('max-height', window.innerWidth <= 480 ? window.innerHeight * 0.6 : 'unset')

        // A parameter key has one row and one binding in each component.
        const seen=new Set()
        comp.find('.settings-param[data-name]').each(function(){
            const key=this.getAttribute('data-name')
            if(seen.has(key))$(this).remove()
            else seen.add(key)
        })
        Params.bind(comp.find('.selector'), comp)

        Params.listener.follow('update_scroll',updateScroll)

        Params.listener.follow('update_scroll_position',updateScrollPosition)

        updateScroll()
    }

    /**
     * Добавляем пользовательские параметры
     */
    function addParams(){
        let params = Api.getParam(name)

        if(params){
            params.forEach(data=>{
                let item
                const type = data.param.type
                if(type === 'title'){
                    item = $('<div class="settings-param-title"><span></span></div>')
                    item.find('span').text(String(data.field.name == null ? '' : data.field.name))
                }
                else if(['select','trigger','input','static','button'].includes(type)){
                    item = $('<div class="settings-param selector"><div class="settings-param__name"></div></div>')
                    item.find('.settings-param__name').text(String(data.field.name == null ? '' : data.field.name))
                    if(type !== 'static') item.attr('data-name',String(data.param.name))
                    if(type !== 'static') item.attr('data-type',type === 'trigger' ? 'toggle' : type)
                    if(type === 'static' || type === 'button') item.attr('data-static','true')
                    if(type === 'button') item.addClass('settings-param--button')
                    if(type === 'input' && data.param.placeholder != null) item.attr('placeholder',String(data.param.placeholder))
                    if(type === 'select' || type === 'trigger' || type === 'input') item.append('<div class="settings-param__value"></div>')
                }
                if(item){
                    const existing=type!=='title'&&type!=='static'&&data.param.name?comp.find('.settings-param[data-name]').filter(function(){return this.getAttribute('data-name')===String(data.param.name)}).first():$()
                    if(existing.length){
                        // Keep the built-in control and attach the registered callbacks once.
                        if(typeof data.onRender==='function')data.onRender(existing)
                        if(typeof data.onChange==='function')existing.data('onChange',data.onChange)
                        return
                    }
                    if(data.field.description) item.append($('<div class="settings-param__descr"></div>').text(String(data.field.description)))

                    if(typeof data.onRender == 'function') data.onRender(item)
                    if(typeof data.onChange == 'function') item.data('onChange', data.onChange)

                    comp.append(item)
                } 
            })
        }
    }
    
    /**
     * Стартуем
     */
    function start(){
        addParams()

        buildEvents()

        if(typeof component_params.last_index !== 'undefined' && component_params.last_index > 0) last = comp.find('.selector').eq(component_params.last_index)[0]

        Controller.add('settings_component',{
            toggle: ()=>{
                Controller.collectionSet(comp)
                Controller.collectionFocus(last,comp)
            },
            up: ()=>{
                Navigator.move('up')
            },
            down: ()=>{
                Navigator.move('down')
            },
            back: ()=>{
                scrl.destroy()
    
                comp.remove()
    
                Params.listener.remove('update_scroll',updateScroll)
                Params.listener.remove('update_scroll_position',updateScrollPosition)

                if(component_params.onBack) component_params.onBack()
                else Controller.toggle('settings')
            }
        })
    }

    start()

    /**
     * Уничтожить
     */
    this.destroy = ()=>{
        scrl.destroy()

        comp.remove()

        comp = null

        Params.listener.remove('update_scroll',updateScroll)
                Params.listener.remove('update_scroll_position',updateScrollPosition)
    }

    /**
     * Рендер
     * @returns {object}
     */
    this.render = ()=>{
        scrl.append(comp)
        
        return scrl.render()
    }
}

export default Component
