const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('src/core/plugins.js','utf8').replace(/^import .*$/gm,'').replace('export default {','globalThis.api = {');
function runtime(){
    const scripts = [], timers = new Map();
    let next = 0, removed = 0;
    const deny = () => { throw new Error('Unexpected external plugin operation'); };
    const context = {
        window:{capsule_builtin_only:true},
        document:{
            createElement(tag){
                assert.equal(tag,'script');
                return {remove(){this.removed=true;}};
            },
            body:{appendChild(script){scripts.push(script);}}
        },
        Request:class {},
        Storage:{get:deny,set:deny},
        Account:{Api:{plugins:deny}},
        Offline:{active:deny},
        OfflinePluginCache:{replay:deny},
        Cache:{getData:deny,rewriteData:deny},
        Utils:{putScriptAsync:deny},
        Settings:{main:()=>({render:()=>({find:()=>({remove:()=>removed++})})})},
        setTimeout(fn){const id=++next;timers.set(id,fn);return id;},
        clearTimeout(id){timers.delete(id);}
    };
    vm.runInNewContext(source,context);
    return {api:context.api,scripts,timers,removed:()=>removed};
}
test('builtins ignore user/cloud/cache plugins and initialize once',async()=>{
    const r=runtime();
    r.api.init();
    assert.equal(r.removed(),1);
    let tasks=0;
    r.api.task(()=>tasks++);
    assert.equal(tasks,1);
    const evil={url:'https://bad.example/plugin.js',status:1};
    assert.equal(r.api.add(evil),false);
    assert.equal(r.api.push(evil),false);
    assert.equal(r.api.remove(evil),false);
    assert.equal(r.api.save(),false);
    assert.equal(r.api.get().length,0);
    let ready=0;
    const p=r.api.load(()=>ready++);
    const q=r.api.load(()=>ready++);
    assert.deepEqual(r.scripts.map(s=>s.src),['./capsule/trailer.js','./capsule/artwork.js','./capsule/wiki.js','./capsule/online.js']);
    r.scripts.forEach(s=>s.onload());
    await Promise.all([p,q]);
    assert.equal(ready,2);
    assert.equal(r.api.loaded().length,4);
    assert.equal(r.timers.size,0);
});
test('failed local asset settles without retrying from network',async()=>{
    const r=runtime();
    const p=r.api.load(()=>{});
    r.scripts[0].onload();
    r.scripts[1].onerror();
    for(const fn of [...r.timers.values()])fn();
    await p;
    assert.equal(r.api.loaded().length,1);
    assert.equal(r.api.errors().length,3);
    assert.equal(r.scripts.length,4);
    assert.ok(r.scripts[1].removed&&r.scripts[2].removed&&r.scripts[3].removed);
    await r.api.load(()=>{});
    assert.equal(r.scripts.length,4);
});
test('all fixed local modules exist and do not use dynamic script execution',()=>{
    for(const name of ['trailer','artwork','wiki','online']){
        const code=fs.readFileSync('index/android-offline/capsule/'+name+'.js','utf8');
        assert.doesNotThrow(()=>new vm.Script(code));
        assert.doesNotMatch(code,/\b(?:eval|new Function)\s*\(|createElement\s*\(\s*['"]script['"]|\.putScript\s*\(|\.getScript\s*\(/);
    }
});

test('embedded online never forwards credentials outside approved HTTPS Skaz hosts or runs RCH relay',()=>{
    const code=fs.readFileSync('index/android-offline/capsule/online.js','utf8');
    const credential=code.slice(code.indexOf('  function skazCredentialTarget('),code.indexOf('  function skazAuthHeaders('));
    const https=code.slice(code.indexOf('  function skazHttpsUrl('),code.indexOf('  // Catalog links are untrusted'));
    const relay=code.slice(code.indexOf('  function ensureRchBridge('),code.indexOf('  function readRchChallenge('));
    const context={URL};
    vm.runInNewContext(credential+https+relay+'\nglobalThis.check=skazCredentialTarget;globalThis.rch=ensureRchBridge;',context);
    for(const url of ['https://online3.skaz.tv/lite/events','http://onlinecf4.skaz.tv/path','https://skaz.tv/'])assert.equal(context.check(url),true,url);
    for(const url of ['https://skaz.tv.attacker.example/','https://unapproved.skaz.tv/','https://online3.skaz.tv:80/','https://attacker@online3.skaz.tv/','https://online3.skaz.tv@attacker.example/','https://127.0.0.1/','http://skaz.tv/'])assert.equal(context.check(url),false,url);
    let result;
    context.rch({rch:true,nws:'wss://example.invalid/'},ok=>result=ok);
    assert.equal(result,false);
    assert.doesNotMatch(code,/\b(?:NativeWsClient|rchInvoke|rchRun)\b|client\.on\(["']RchClient["']/);
});

test('Skaz device approval uses separate in-memory account, validated credentials and scoped requests',()=>{
 const code=fs.readFileSync('index/android-offline/capsule/online.js','utf8');
 const start=code.indexOf('  var skazApproval='),end=code.indexOf('  // Personal-use embedded profile.',start);
 const auth=code.slice(code.indexOf('  function skazCredentialTarget('),code.indexOf('  var Network ='));
 const https=code.slice(code.indexOf('  function skazHttpsUrl('),code.indexOf('  // Catalog links are untrusted'));
 const context={URL,window:{},Lampa:{Storage:{get:(key)=>key==='aesgcmkey'?'transport-test':''},Utils:{addUrlComponent:(u,p)=>u+(u.includes('?')?'&':'?')+p}}};
 vm.runInNewContext('var responseMemory={},responseMemoryOrder=[];'+code.slice(start,end)+auth+https+';globalThis.headers=skazAuthHeaders;globalThis.account=account;',context);
 const set=context.window.__capsuleSetSkazApproval;
 const endpoint='https://online3.skaz.tv/lite/events';
 assert.equal(set({uid:'bad',email:'a@example.org',key:'test'}),false);
 assert.equal(set({uid:'1234abcd',email:'a@example.org',key:'bad\nkey'}),false);
 assert.equal(set({uid:'1234abcd',email:'a@example.org',key:'test'}),true);
 assert.equal(context.headers(endpoint)['X-Kit-AesGcm'],'transport-test');
 assert.match(context.account(endpoint),/account_email=a%40example.org/);
 assert.match(context.account(endpoint),/uid=1234abcd/);
 assert.equal(context.headers('https://evil.example/')['X-Kit-AesGcm'],undefined);
 assert.equal(context.account('https://evil.example/'),'https://evil.example/');
 assert.equal(set({uid:'1234abcd',email:'',key:''}),true);
 assert.equal(context.headers(endpoint)['X-Kit-AesGcm'],'transport-test');
 assert.doesNotMatch(context.account(endpoint),/account_email=/);
 assert.doesNotMatch(code,/Storage\.get\('(account_email|lampac_unic_id)'/);
});
