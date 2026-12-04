const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const source=fs.readFileSync('index/android-offline/cinema-native.js','utf8');
function runtime(){
 const classes=new Set(), body={classList:{contains:x=>classes.has(x),toggle:(x,v)=>{if(v)classes.add(x);else classes.delete(x)}},querySelector:()=>null,querySelectorAll:()=>[]};
 const window={show_app:true,appready:true};
 const Lampa={Activity:{active:()=>({component:'custom_plugin',title:'Plugin'})},Controller:{enabled:()=>({name:'content'})},Player:{opened:()=>false}};
 window.Lampa=Lampa;
 const context={window,Lampa,document:{body,querySelector:()=>null,querySelectorAll:()=>[]},navigator:{onLine:true},getComputedStyle:()=>({display:'block',visibility:'visible'})};
 vm.runInNewContext(source,context);
 return {api:window.CinemaNative,classes,window,Lampa};
}
test('unknown plugin screen never hides the original UI',()=>{
 const r=runtime(); const view=r.api.snapshot();
 assert.equal(view.route,'surface');assert.equal(view.ready,true);
 assert.equal(r.classes.has('cinema-scoped'),false);
});
test('bridge failures keep the original interface available',()=>{
 const r=runtime();r.Lampa.Activity.active=()=>{throw new Error('plugin failure')};
 assert.equal(r.api.snapshot().route,'surface');
});
test('native action tokens cannot target arbitrary URLs',()=>{
 const r=runtime();r.api.snapshot();
 assert.equal(r.api.activate('https://example.org/'),false);
 assert.equal(r.api.command('eval','alert(1)'),false);
});

test('missing runtime data remains a non-destructive pending state',()=>{
 const r=runtime();r.window.appready=false;
 assert.equal(r.api.snapshot().route,'pending');
 assert.equal(r.classes.has('cinema-scoped'),false);
});
