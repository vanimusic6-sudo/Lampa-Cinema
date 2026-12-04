import Api from '../../../core/api/api'
import Color from '../../../utils/color'
import Template from '../../../interaction/template'

export default {
    onCreate: function(){
        const im = this.html.find('.full--poster')
        const image = im[0]
        if(!image) return
        this.img_poster = image
        if(this.card.adult){
            const filter = Template.elem('div', {class: 'card__filter'})
            filter.style.backgroundImage = 'url(' + Color.circlePattern(20) + ')'
            im.after(filter)
        }
        const parent = im.parent()
        const backdrop = (!this.card.adult && (window.innerWidth <= 480)) && (this.card.backdrop_path ? Api.img(this.card.backdrop_path,'w780') : this.card.background_image)
        const candidates = [backdrop, this.card.img, './img/img_broken.svg'].filter((url,i,all)=>typeof url === 'string' && url && all.indexOf(url) === i)
        parent.toggleClass('background--poster',Boolean(backdrop))
        let attempt = 0
        const load = ()=>{
            if(attempt >= candidates.length){ parent.addClass('loaded poster--missing'); image.onerror = null; return }
            parent.toggleClass('with-out', window.innerWidth <= 480)
            parent.toggleClass('poster--fallback',Boolean(backdrop && candidates[attempt] !== backdrop))
            image.src = candidates[attempt++]
        }
        image.decoding = 'async'
        image.onload = ()=>{ parent.addClass('loaded'); image.onerror = null }
        image.onerror = load
        load()
    }
}
