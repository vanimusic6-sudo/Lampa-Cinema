/**
 * Последовательное выполнение задач
 * @param {Array} data - массив данных для обработки
 * @property {function(object, function)} onProgress - функция, которая будет вызвана для каждого элемента массива, принимает элемент и функцию next для продолжения
 * @property {function()} onComplite - функция, которая будет вызвана по завершении всех задач
 * @example
 * let task = new Task([1,2,3,4,5])
 * task.onProgress = (item, next)=>{
 *   console.log('Process item:', item)
 *  next() //обязательно вызвать для продолжения
 * }
 * task.onComplite = ()=>{
 *  console.log('All items processed')
 * }
 * task.start() //начать выполнение
 */
function Task(data){
    this.data = data
    this.work = 0
    this.need = data.length
    let state='new',running=false,waiting=false
    this.check=()=>{
        if(state==='running'&&!waiting&&this.work>=this.need){
            state='done';this.onComplite()
        }
    }
    this.next=()=>{
        if(state==='new')state='running'
        if(state!=='running'||running||waiting)return
        running=true
        try{
            while(state==='running'&&!waiting&&this.work<this.need){
                waiting=true
                let called=false
                this.onProgress(this.data[this.work],()=>{
                    if(called||state!=='running')return
                    called=true;waiting=false;this.work++
                    if(!running)this.next()
                })
            }
        }finally{running=false}
        this.check()
    }
    this.start=()=>{
        if(state!=='new')return
        state='running';this.next()
    }
}
export default Task
