export default{
    onInit: function(){
        this.next_wait=false
        this.cinemaRevision=0
        this.cinemaEnded=false
        this.cinemaPageError=false
        this.cinemaPage=(request=false)=>{
            const more=!!(!this.destroyed&&(this.loaded.length||!this.cinemaEnded)&&(this.items.length||this.cinemaPageError))
            if(!request)return {more,loading:!!this.next_wait,error:!!this.cinemaPageError,revision:this.cinemaRevision}
            if(!more||this.next_wait||this.loaded.length&&this.cinemaDrainTimer||(!window.CinemaNative&&Date.now()-this.builded_time<1000))return false
            if(this.loaded.length){this.emit('pushLoaded');this.cinemaRevision++;return true}
            this.emit('loadNext');return true
        }

        this.builded_time = Date.now()
    },

    onBuild: function(){
        this.scroll.onEnd = window.CinemaNative?null:this.emit.bind(this, 'loadNext')

        this.builded_time = Date.now()

    },

    // Warm the first viewport with actual rows as soon as the provider returns.
    // The same next_wait gate handles both startup and later scroll demand.
    onCinemaFill: function(){
        if(this.cinemaInitialRows&&!this.destroyed&&this.activity.is_started&&!this.next_wait&&!this.loaded.length&&!this.cinemaEnded&&!this.cinemaPageError&&this.items.length>0&&this.items.length<this.cinemaInitialRows)this.emit('loadNext')
    },
    onStart: function(){
        if(this.cinemaInitialRows)Promise.resolve().then(()=>{if(!this.destroyed)this.emit('cinemaFill')})
    },
    onCinemaDrain: function(){
        this.cinemaDrainTimer=null
        if(this.destroyed)return
        if(this.loaded.length){this.emit('pushLoaded');this.cinemaRevision++}
        if(this.loaded.length)this.cinemaDrainTimer=setTimeout(()=>this.emit('cinemaDrain'),32)
        else if(this.cinemaInitialRows)Promise.resolve().then(()=>{if(!this.destroyed)this.emit('cinemaFill')})
    },
    onDestroy: function(){clearTimeout(this.cinemaDrainTimer)},

    onLoadNext: function(){
        if(!this.cinemaEnded && !this.next_wait && (this.items.length||this.cinemaPageError) && (window.CinemaNative||this.builded_time < Date.now() - 1000)){
            this.next_wait = true
            this.cinemaPageError=false

            this.emit('next', (new_data)=>{
                this.next_wait = false
                this.cinemaRevision++

                if(this.destroyed) return

                if(!Array.isArray(new_data)||!new_data.length){this.cinemaEnded=true;return}
                const size=window.CinemaNative?1:this.limit_view
                let split_total = Math.ceil(new_data.length / size)

                // Разбиваем на части, чтобы не лагал браузер
                for(let i = 0; i < split_total; i++){
                    this.loaded.push(new_data.slice(i * size, (i + 1) * size))
                }
                
                // Если нет анимации у скрола, то можно грузить сразу
                if(window.CinemaNative){this.emit('cinemaDrain')}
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