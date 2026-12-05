import Arrays from './arrays'

/**
 * Прогресс выполнения нескольких асинхронных задач
 * @example
 * let progress = new Progress()
 * progress.append((done)=>{ // какая-то асинхронная задача
 *     done(data) // по завершении вызываем done с результатом
 * })
 * progress.append([ // можно добавить массив задач одним вызовом
 *     (done)=>{ // какая-то асинхронная задача
 *        done(data) // по завершении вызываем done с результатом
 *    },
 *   (done)=>{ // какая-то асинхронная задача
 *       done(data) // по завершении вызываем done с результатом
 *  }
 * ])
 * progress.start((result)=>{ // запуск всех задач
 *     console.log(result) // массив результатов всех задач
 * })
 */
function Progress(){
    let works=[]
    let running=false
    this.append=call=>{
        if(Arrays.isArray(call))works=works.concat(call.filter(fn=>typeof fn==='function'))
        else if(typeof call==='function')works.push(call)
    }
    this.start=complete=>{
        if(running||typeof complete!=='function')return
        running=true
        const batch=works.slice(),result=new Array(batch.length)
        let remaining=batch.length
        if(!remaining){running=false;complete(result);return}
        batch.forEach((fun,i)=>{
            let done=false
            const finish=data=>{
                if(done)return
                done=true;result[i]=data
                if(--remaining===0){running=false;complete(result)}
            }
            try{fun(finish)}catch(e){if(done)throw e;console.warn('Progress','task error:',e.message);finish(undefined)}
        })
    }
}
export default Progress
