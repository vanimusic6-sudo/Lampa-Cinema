export default{
    onInit: function(){
        this.next_wait=false
        this.cinemaRevision=0
        this.cinemaEnded=false
        this.cinemaPageError=false
        this.cinemaPage=(request=false)=>{
            const more=!!(!this.destroyed&&(this.loaded.length||!this.cinemaEnded)&&(this.items.length||this.cinemaPageError))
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
        if(!this.cinemaEnded && !this.next_wait && (this.items.length||this.cinemaPageError) && (window.CinemaNative||this.builded_time < Date.now() - 1000)){
            this.next_wait = true

            this.emit('next', (new_data)=>{
                this.next_wait = false
                this.cinemaRevision++

                if(!this.items.length || this.destroyed) return

                if(!Array.isArray(new_data)||!new_data.length){this.cinemaEnded=true;return}
                let split_total = Math.ceil(new_data.length / this.limit_view)

                // Разбиваем на части, чтобы не лагал браузер
                for(let i = 0; i < split_total; i++){
                    this.loaded.push(new_data.slice(i * this.limit_view, (i + 1) * this.limit_view))
                }
                
                // Если нет анимации у скрола, то можно грузить сразу
                if(window.CinemaNative){const batches=this.loaded.length;for(let i=0;i<batches;i++)this.emit('pushLoaded')}
                else if(!this.scroll.animated()) this.scroll.onAnimateEnd()
            },(error)=>{
                this.next_wait = false
                this.cinemaRevision++
                if(error&&error.end)this.cinemaEnded=true
                else this.cinemaPageError=true
            })
        }
    }
}