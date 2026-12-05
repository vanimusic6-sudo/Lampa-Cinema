import Subscribe from '../utils/subscribe'

/** IndexedDB adapter. A write is durable only when its transaction completes. */
export default class IndexedDB {
    constructor(database_name,tables=[],version=3){
        this.listener=Subscribe()
        this.database_name='lampa_'+database_name
        this.tables=tables
        this.version=version
        this.db=null
        this.opening=null
        this.logs=true
    }
    log(err,store_name){
        if(this.logs)console.log('DB',this.database_name+(store_name?'_'+store_name:''),err)
    }
    openDatabase(){
        if(this.db)return Promise.resolve()
        if(this.opening)return this.opening
        const pending=new Promise((resolve,reject)=>{
            const base=window.indexedDB||window.webkitIndexedDB||window.mozIndexedDB
            if(!base)return reject(new Error('Not supported'))
            if(!this.tables.length)return reject(new Error('No tables'))
            const request=base.open(this.database_name,this.version)
            let settled=false
            const fail=error=>{if(settled)return;settled=true;reject(error)}
            request.onerror=()=>fail(request.error||new Error('Database open failed'))
            request.onblocked=()=>fail(new Error('Database upgrade blocked'))
            request.onupgradeneeded=event=>{
                if(settled){try{request.transaction.abort()}catch(e){};return}
                const db=event.target.result
                for(const name of this.tables)if(!db.objectStoreNames.contains(name))db.createObjectStore(name,{keyPath:'key'})
            }
            request.onsuccess=event=>{
                const db=event.target.result
                if(settled){db.close();return}
                settled=true
                this.db=db
                db.onversionchange=()=>{db.close();if(this.db===db)this.db=null}
                db.onclose=()=>{if(this.db===db)this.db=null}
                resolve()
            }
        })
        this.opening=pending.finally(()=>{this.opening=null})
        return this.opening
    }
    transaction(stores,mode,work){
        return new Promise((resolve,reject)=>{
            if(!this.db)return reject(new Error('Database not open'))
            const tx=this.db.transaction(stores,mode)
            let value,failed=false
            const fail=error=>{
                if(failed)return
                failed=true
                reject(error||new Error('Database transaction failed'))
            }
            const abort=error=>{fail(error);try{tx.abort()}catch(e){}}
            tx.oncomplete=()=>{if(!failed)resolve(value)}
            tx.onabort=()=>fail(tx.error||new Error('Database transaction aborted'))
            tx.onerror=()=>fail(tx.error||new Error('Database transaction failed'))
            const result=v=>{value=v}
            const watch=(request,success)=>{
                request.onerror=()=>abort(request.error)
                request.onsuccess=event=>{if(failed)return;try{success(event)}catch(e){abort(e)}}
            }
            try{work(tx,result,watch,abort)}catch(e){abort(e)}
        })
    }
    addData(store,key,value){
        return this.transaction([store],'readwrite',(tx,result,watch)=>watch(tx.objectStore(store).add({key,value,time:Date.now()}),result))
    }
    getData(store,key,life_time=-1,return_meta=false){
        return this.transaction([store],'readonly',(tx,result,watch)=>{
            const table=tx.objectStore(store)
            watch(key?table.get(key):table.getAll(),event=>{
                const entry=event.target.result
                if(!entry)return result(null)
                if(!key)return result(return_meta?entry:entry.map(r=>r.value))
                const fresh=Number(life_time)===-1||Date.now()<entry.time+life_time*60000
                result(fresh?(return_meta?entry:entry.value):null)
            })
        })
    }
    getDataAnyCase(store,key,life_time,return_meta=false){
        return this.getData(store,key,life_time,return_meta).catch(()=>null)
    }
    updateData(store,key,value){
        return this.transaction([store],'readwrite',(tx,result,watch,abort)=>{
            const table=tx.objectStore(store)
            watch(table.get(key),event=>{
                const entry=event.target.result
                if(!entry)return abort(new Error('No data found with the given key'))
                watch(table.put({...entry,value,time:Date.now()}),result)
            })
        })
    }
    rewriteData(store,key,value){
        return this.transaction([store],'readwrite',(tx,result,watch)=>watch(tx.objectStore(store).put({key,value,time:Date.now()}),result))
    }
    deleteData(store,key){
        return this.transaction([store],'readwrite',(tx,result,watch)=>watch(tx.objectStore(store).delete(key),result))
    }
    clearTable(store){
        return this.transaction([store],'readwrite',(tx,result,watch)=>watch(tx.objectStore(store).clear(),()=>result(undefined)))
    }
    clearAll(exclude=[]){
        if(!this.db)return Promise.reject(new Error('Database not open'))
        const stores=Array.from(this.db.objectStoreNames).filter(name=>!exclude.includes(name))
        if(!stores.length)return Promise.resolve()
        return this.transaction(stores,'readwrite',(tx,result,watch)=>{
            for(const store of stores)watch(tx.objectStore(store).clear(),()=>{})
        })
    }
}
