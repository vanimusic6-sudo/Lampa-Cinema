// GPL-2.0-only. A real featured card, using the standard Lampa line/card lifecycle.
export function featureRows(rows){
    if(!Array.isArray(rows)) return rows
    for(const row of rows){
        if(!row || !Array.isArray(row.results) || row.params && (row.params.type || row.params.createInstance)) continue
        const film = row.results.find(item => item && item.id &&
            (!item.media_type || item.media_type === 'movie' || item.media_type === 'tv') &&
            (item.source === 'tmdb' || item.source === 'cub') &&
            typeof (item.title || item.name) === 'string' &&
            (item.title || item.name).trim() &&
            typeof item.backdrop_path === 'string' && /^\/[\w.-]+$/.test(item.backdrop_path) &&
            !(item.params && item.params.createInstance))
        if(!film) continue
        // Keep the original catalogue rows and data intact, including any plugin hooks.
        return [{
            title: '',
            source: film.source,
            total_pages: 1,
            params: {type: 'cinema-feature', items: {view: 1, mapping: 'line', align_left: true}},
            results: [Object.assign({}, film, {params: {}})]
        }].concat(rows)
    }
    return rows
}

export function decorateFeature(card, data, image, label, section){
    const poster = card.getPosterPath
    if(typeof poster === 'function' && image){
        card.getPosterPath = function(){
            return this.img_errors ? poster.call(this) : image
        }
    }
    card.use({
        onCreate: function(){
            const view = this.html.querySelector('.card__view')
            if(!view) return
            const title = String(data.title || data.name || '')
            this.html.classList.add('cinema-feature-card')
            this.html.setAttribute('aria-label', title)
            const copy = document.createElement('div')
            copy.className = 'cinema-feature__copy'
            function add(cls, value){
                if(!value) return
                const el = document.createElement('div')
                el.className = cls
                el.textContent = value
                copy.appendChild(el)
            }
            add('cinema-feature__eyebrow', section)
            add('cinema-feature__title', title)
            const year = String(data.release_date || data.first_air_date || '').slice(0,4)
            const rating = Number(data.vote_average)
            add('cinema-feature__meta', [(/^\d{4}$/.test(year) ? year : ''), (Number.isFinite(rating) && rating > 0 ? '★ ' + rating.toFixed(1) : '')].filter(Boolean).join('  ·  '))
            if(typeof data.overview === 'string') add('cinema-feature__description', data.overview)
            add('cinema-feature__action', label + '  ›')
            // The card itself is the one selectable control; its original enter/long-press
            // callbacks, focus collection and context menu are not replaced.
            view.appendChild(copy)
        }
    })
}
