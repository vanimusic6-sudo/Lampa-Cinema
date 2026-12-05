export default {
    onInit: function(){
        this.next_wait=false
        this.cinemaRevision=0
        this.cinemaPageError=false
        this.cinemaPage=(request=false)=>{
            const more=!!(this.items.length&&!this.destroyed&&(this.loaded.length||Number(this.object.page||1)<Number(this.total_pages||1)))
            if(!request)return {more,loading:!!this.next_wait,error:!!this.cinemaPageError,revision:this.cinemaRevision}
            if(!more||this.next_wait||(!window.CinemaNative&&Date.now()-this.builded_time<1000))return false
            this.cinemaPageError=false
            if(this.loaded.length){this.emit('pushLoaded');this.cinemaRevision++;return true}
            this.emit('loadNext');return true
        }

        this.builded_time = Date.now()
    },

    onBuild: function(){
        this.scroll.onEnd = this.emit.bind(this, 'loadNext')

        this.builded_time = Date.now()
    },

    onLoadNext: function(){
        if(!this.next_wait && this.items.length && (window.CinemaNative||this.builded_time < Date.now() - 1000) && this.object.page < this.total_pages){
            this.next_wait = true

            const previous=Number(this.object.page||1)
            this.object.page=previous+1

            this.emit('next', (new_data)=>{
                this.next_wait = false
                this.cinemaRevision++

                if(!this.items.length || this.destroyed) return

                if(!new_data||!Array.isArray(new_data.results)){this.object.page=previous;this.cinemaPageError=true;return}
                if(Number.isFinite(Number(new_data.page)))this.object.page=Math.max(this.object.page,Number(new_data.page))
                if(!new_data.results.length){if(Number.isFinite(Number(new_data.total_pages)))this.total_pages=Number(new_data.total_pages);return}
                if(Number.isFinite(Number(new_data.total_pages)))this.total_pages=Math.max(this.object.page,Number(new_data.total_pages))
                let split_total = Math.ceil(new_data.results.length / this.limit_view)

                // Разбиваем на части, чтобы не лагал браузер
                for(let i = 0; i < split_total; i++){
                    this.loaded.push(new_data.results.slice(i * this.limit_view, (i + 1) * this.limit_view))
                }
                
                // Если нет анимации у скрола, то можно грузить сразу
                if(window.CinemaNative){const batches=this.loaded.length;for(let i=0;i<batches;i++)this.emit('pushLoaded')}
                else if(!this.scroll.animated()) this.scroll.onAnimateEnd()
                else this.emit('scroll')
            },()=>{
                this.next_wait = false
                this.object.page=previous
                this.cinemaPageError=true
            })
        }
    }
}