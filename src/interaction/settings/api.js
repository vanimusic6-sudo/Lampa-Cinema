import Template from '../template'
import Params from './params'

let components=Object.create(null)
let params=Object.create(null)
const validKey=value=>typeof value==='string'&&value.length>0&&value.length<=160&&!['__proto__','constructor','prototype'].includes(value)

/**
 * Добавить компонент
 * @param {{component:string, icon:string, name:string}} data 
 */
function addComponent(data){
    if(!data||!validKey(data.component))return
    components[data.component] = data

    // Re-registration updates metadata, not an existing settings template.
    if(!Template.string('settings_'+data.component))Template.add('settings_'+data.component, '<div></div>')
}

/**
 * Получить компонент
 * @param {string} component 
 * @returns {{component:string, icon:string, name:string}}
 */
function getComponent(component){
    return components[component]
}

/**
 * Удалить компонент
 * @param {string} component
 */
function removeComponent(component){
    delete components[component]
    delete params[component]
}

/**
 * Добавить параметр
 * @param {{component:string, param:{name:string, type:string, values:string|object, default:string|boolean}, field:{name:string, description:string|undefined}, onRender:((item)=>void)|undefined, onChange?:((e)=>void)|undefined}} data 
 */
function addParam(data){
    if(!data||!validKey(data.component)||!data.param||typeof data.param!=='object')return
    if(!['title','static'].includes(data.param.type)&&!validKey(data.param.name))return
    if(!params[data.component]) params[data.component] = []

    const entries=params[data.component]
    const name=data.param.name
    const index=typeof name==='string'&&name.length&& !['title','static'].includes(data.param.type)?entries.findIndex(entry=>entry.param.name===name&&!['title','static'].includes(entry.param.type)):-1
    if(index>=0)entries[index]=data
    else entries.push(data)

    if(data.param.type == 'select' || data.param.type == 'input') Params.select(data.param.name, data.param.values, data.param.default)
    if(data.param.type == 'trigger') Params.trigger(data.param.name, data.param.default)
}

/**
 * Получить параметры
 * @param {string} component 
 * @returns {[{component:string, param:{name:string, type:string, values:string|object, default:string|boolean}, field:{name:string, description:string|undefined}, onRender:((item)=>void)|undefined, onChange?:((e)=>void)|undefined}]}
 */
function getParam(component){
    return params[component]
}
/**
 * Удалить параметры
 * @param {string} component 
 */
function removeParams(component){
    delete params[component]
}

/**
 * Получить все компоненты
 * @returns {{name:{component:string, icon:string, name:string}}}
 */
function allComponents(){
    return components
}

/**
 * Получить все параметры
 * @returns {{component:[{component:string, param:{name:string, type:string, values:string|object, default:string|boolean}, field:{name:string, description:string|undefined}, onRender:((item)=>void)|undefined, onChange?:((e)=>void)|undefined}]}}
 */
function allParams(){
    return params
}

export default {
    allComponents,
    allParams,

    addComponent,
    addParam,

    getParam,
    getComponent,
    
    removeComponent,
    removeParams
}