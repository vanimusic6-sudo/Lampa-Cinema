import {test} from 'node:test'
import assert from 'node:assert/strict'
import {featureRows} from '../../src/components/cinema-feature.js'

test('feature preserves catalogue and uses actual film identity', () => {
    const film={id:42,source:'tmdb',title:'Длинное название фильма',backdrop_path:'/image.jpg',params:{style:{name:'default'}}}
    const rows=[{title:'Catalogue',results:[film]}]
    const result=featureRows(rows)
    assert.equal(result.length,2)
    assert.equal(result[1],rows[0])
    assert.equal(result[0].results[0].id,film.id)
    assert.notEqual(result[0].results[0],film)
    assert.deepEqual(result[0].results[0].params,{})
    assert.deepEqual(film.params,{style:{name:'default'}})
})
test('empty or unsupported metadata does not create a fake feature', () => {
    const rows=[{results:[{id:1,source:'tmdb',title:'Film',backdrop_path:'javascript:alert(1)'}]}]
    assert.equal(featureRows(rows),rows)
    assert.deepEqual(featureRows([]),[])
    assert.equal(featureRows(null),null)
})
test('custom plugin rows and person records are untouched', () => {
    const film={id:1,source:'tmdb',title:'Film',backdrop_path:'/cover.jpg'}
    const rows=[{params:{type:'custom'},results:[film]},{results:[{...film,media_type:'person'}]}]
    assert.equal(featureRows(rows),rows)
})
