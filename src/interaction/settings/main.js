import Template from '../../interaction/template'
import Controller from '../../core/controller'
import Scroll from '../../interaction/scroll'
import Api from './api'

function Main(){
    let comp
    let scrl = new Scroll({mask:true,over:true,step:200})
    let last

    /**
     * Создать
     */
    this.create = ()=>{
        comp = Template.get('settings_main')
        comp.find('.settings-folder').attr('data-cin-builtin','true')

        if(!window.lampa_settings.account_use) comp.find('[data-component="account"]').remove()
        if(!window.lampa_settings.plugins_use) comp.find('[data-component="plugins"]').remove()
        if(!Lampa.Platform.is('apple_tv')) comp.find('[data-component="appletv"]').remove()

        if(!window.lampa_settings.torrents_use){
            comp.find('[data-component="parser"]').remove()
            comp.find('[data-component="server"]').remove()
        }

        scrl.render().css('max-height', window.innerWidth <= 480 ? window.innerHeight * 0.6 : 'unset')
        scrl.append(comp)
        scrl.addSwipeDown(this.swipeAction)

        this.update()
    }

    /**
     * Обновить события
     */
    this.update = ()=>{
        let components = Api.allComponents()

        const findSection = id => comp.find('.settings-folder[data-component]').filter(function(){return $(this).attr('data-component') === String(id)})
        comp.find('[data-cin-registered]').each(function(){
            if(!Object.prototype.hasOwnProperty.call(components, $(this).attr('data-component'))) $(this).remove()
        })
        for(const name of Object.keys(components)){
            const added = components[name]
            if(!added || findSection(name).length) continue
            const item = $('<div class="settings-folder selector" data-cin-registered="true"><div class="settings-folder__icon"></div><div class="settings-folder__name"></div></div>')
            item.attr('data-component',name)
            // The icon is explicitly trusted plugin markup, as in the existing SettingsApi contract.
            if(added.icon) item.find('.settings-folder__icon').html(added.icon)
            item.find('.settings-folder__name').text(added.name == null ? name : String(added.name))
            const anchor = added.before ? findSection(added.before).first() : added.after ? findSection(added.after).first() : $()
            if(anchor.length && added.before) anchor.before(item)
            else if(anchor.length && added.after) anchor.after(item)
            else comp.append(item)
        }
        comp.find('.selector').unbind('hover:focus').on('hover:focus',(event)=>{
            last = event.currentTarget

            scrl.update($(event.currentTarget),true)
        }).unbind('hover:hover hover:touch').on('hover:hover hover:touch',(event)=>{
            last = event.currentTarget

            Navigator.focused(event.currentTarget)
        }).filter(function(){
            const id=$(this).attr('data-component')
            return !$(this).is('[data-static]')&&(Object.prototype.hasOwnProperty.call(components,id)||$(this).is('[data-cin-builtin]'))
        }).unbind('hover:enter').on('hover:enter',(event)=>{
            this.render().detach()

            this.onCreate($(event.currentTarget).attr('data-component'))
        })
    }

    /**
     * Сделать активным
     */
    this.active = function(){
        Controller.collectionSet(comp)
        Controller.collectionFocus(last,comp)

        scrl.height($('.settings__head'))
    }

    /**
     * Рендер
     * @returns {object}
     */
    this.render = ()=>{
        return scrl.render()
    }
}

export default Main
