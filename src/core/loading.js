import Task from '../utils/task'

const priority=[]
const deferred=[]
let phase='idle'
function queue(call){if(phase==='idle'&&typeof call==='function')priority.push(call)}
function secondary(call){if(phase==='idle'&&typeof call==='function')deferred.push(call)}
function start(timeout=16000){
    if(phase!=='idle')return
    phase='priority'
    const budget=Number.isFinite(timeout)?Math.max(0,Math.min(60000,timeout)):16000
    const task=new Task(priority.slice())
    task.onProgress=(call,next)=>{
        let settled=false,timer
        const finish=()=>{
            if(settled)return
            settled=true;clearTimeout(timer);next()
        }
        timer=setTimeout(finish,budget)
        try{call(finish)}catch(e){console.warn('Loader','queue task error:',e.message);finish()}
    }
    task.onComplite=()=>{
        phase='secondary'
        priority.length=0
        const secondaryBatch=deferred.splice(0)
        for(const call of secondaryBatch)try{call(()=>{})}catch(e){console.warn('Loader','secondary task error:',e.message)}
        phase='done'
    }
    task.start()
}
export default {queue,secondary,start}
