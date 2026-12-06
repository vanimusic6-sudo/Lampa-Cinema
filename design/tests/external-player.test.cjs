const test=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');
function runtime(){
 let accept,now=1000,token=0;const timers=new Map(),sent=[];
 const port={postMessage:data=>sent.push(JSON.parse(data))};
 const win={lampa_offline_bundle:true,location:{origin:'https://appassets.androidplatform.net'},addEventListener:(name,fn)=>accept=fn,removeEventListener(){}};
 const src=fs.readFileSync('src/core/offline_player.js','utf8').replace('export default {','return {');
 const api=new Function('window','URL','Date','setTimeout','clearTimeout',src)(win,URL,{now:()=>now},(fn,delay)=>{timers.set(++token,{fn,delay});return token},id=>timers.delete(id));
 accept({source:null,data:'lampa-offline-player',ports:[port]});
 return {api,sent,timers,reply:data=>port.onmessage({data:JSON.stringify(data)})};
}
test('external chooser pending is not success and only matching result settles',async()=>{
 const r=runtime();let result;
 const p=r.api.open({url:'https://media.example/video.mp4'}).then(x=>result=x);const id=r.sent[0].id;
 r.reply({id,pending:true,opened:false});await Promise.resolve();assert.equal(result,undefined);assert.equal([...r.timers.values()][0].delay,62000);
 r.reply({id:id+1,opened:true});await Promise.resolve();assert.equal(result,undefined);
 r.reply({id,opened:true});await p;assert.equal(result,true);assert.equal(r.timers.size,0);
});
test('external chooser cancellation and duplicate messages cannot launch a second request',async()=>{
 const r=runtime();const p=r.api.open({url:'https://media.example/video.mp4'});const id=r.sent[0].id;
 assert.equal(await r.api.open({url:'https://media.example/other.mp4'}),false);assert.equal(r.api.reset(),false);
 r.reply({id,pending:true});r.reply({id,opened:false});assert.equal(await p,false);
 const next=r.api.open({url:'https://media.example/next.mp4'});r.reply({id,opened:true});
 r.reply({id:r.sent[1].id,opened:false});assert.equal(await next,false);
});
test('external player timeout and invalid URLs settle safely',async()=>{
 const r=runtime();assert.equal(await r.api.open(null),false);assert.equal(await r.api.open({url:'file:///secret'}),false);
 const p=r.api.open({url:'https://media.example/video.mp4'});[...r.timers.values()][0].fn();assert.equal(await p,false);assert.equal(r.api.reset(),true);
});

test('Cinema keeps ordinary playback inside the app; external Android is opt-in',()=>{
 const mode=runtime().api.cinemaPlaybackMode;
 assert.equal(mode(undefined,'android'),'inner');
 assert.equal(mode('android','inner'),'inner');
 assert.equal(mode(undefined,'android_native'),'inner');
 assert.equal(mode(undefined,'inner'),'inner');
 assert.equal(mode(undefined,'android_external'),'android_external');
 assert.equal(mode('android_external','inner'),'android_external');
 assert.equal(mode('inner','android_external'),'inner');
 assert.equal(mode('lampa','android_external'),'inner');
});
test('Cinema playback applies the in-app routing and PiP guard',()=>{
 const player=fs.readFileSync('src/interaction/player.js','utf8');
 const video=fs.readFileSync('src/interaction/player/video.js','utf8');
 assert.ok(player.includes('OfflinePlayer.cinemaPlaybackMode(launch_player,Storage.field(player_need))'));
 assert.ok(player.includes("cinema ? launch_player==='android_external'"));
 assert.ok(video.includes("video.setAttribute('disablepictureinpicture','')"));
 assert.ok(video.includes('function enterToPIP(){\n    if(window.CinemaNative)return'));
});

test('native Android playback uses same-app request and records only matching result',async()=>{
 const r=runtime(),saved=[];
 const p=r.api.open({url:'https://media.example/video.mp4',timeline:{time:12,handler:(...args)=>saved.push(args)}},false,true);
 const id=r.sent[0].id;assert.equal(r.sent[0].action,'native');assert.equal(r.sent[0].position,12000);
 r.reply({id,opened:true});assert.equal(await p,true);
 r.reply({id:id+1,playback:true,position:30,duration:100});assert.equal(saved.length,0);
 assert.equal(await r.api.open({url:'https://media.example/second.mp4'},false,true),false);
 r.reply({id,playback:true,position:30,duration:100});
 assert.deepEqual(saved,[[30,30,100]]);
 r.reply({id,playback:true,position:80,duration:100});assert.equal(saved.length,1);
});

test('own player never routes through failing VideoView by default',()=>{
 const player=fs.readFileSync('src/interaction/player.js','utf8');
 assert.ok(!player.includes("else if(cinema&&launch_player==='android_native')"));
 const bridge=fs.readFileSync('index/android-offline/cinema-native.js','utf8');
 for(const command of ['player_episode','player_previous','player_next','player_speed','player_fit','player_volume','player_auto','player_retry'])assert.ok(bridge.includes("name==='"+command+"'"));
});
