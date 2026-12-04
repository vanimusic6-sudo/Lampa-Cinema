import {readFileSync} from 'node:fs'
import vm from 'node:vm'
import {expect, test, vi} from 'vitest'

function load(path, globals){
    const source = readFileSync(new URL('../src/' + path, import.meta.url), 'utf8')
        .replace(/^import .*$/gm, '').replace('export default ', 'globalThis.module = ')
    const context = vm.createContext(globals)
    vm.runInContext(source, context)
    return context.module
}

test('only the native message can connect the HTTPS player channel', async ()=>{
    let connect
    const port = {postMessage: vi.fn()}
    const window = {
        lampa_offline_bundle: true,
        location: {origin:'https://appassets.androidplatform.net'},
        addEventListener: (_,listener)=>{connect = listener},
        removeEventListener: vi.fn()
    }
    const player = load('core/offline_player.js', {window, URL, setTimeout, clearTimeout})
    const movie = {url:'https://example.com/movie.m3u8', title:'Film', timeline:{time:91}}
    connect({source:{}, data:'lampa-offline-player', ports:[port]})
    expect(await player.open(movie)).toBe(false)
    expect(port.postMessage).not.toHaveBeenCalled()

    connect({source:null, data:'lampa-offline-player', ports:[port]})
    expect(await player.open({url:'intent://untrusted'})).toBe(false)
    expect(await player.open({url:'https://user:pass@example.com/movie.m3u8'})).toBe(false)
    expect(await player.open({url:'https://appassets.androidplatform.net/lampa-clean/'})).toBe(false)
    const pending = player.open(movie)
    const request = JSON.parse(port.postMessage.mock.calls[0][0])
    expect(request).toMatchObject({url:movie.url, position:91000, youtube:false})
    port.onmessage({data: JSON.stringify({id:request.id + 1, opened:true})})
    expect(player.open(movie)).toBe(pending)
    port.onmessage({data: JSON.stringify({id:request.id, opened:true})})
    expect(await pending).toBe(true)
})

test('trailer settings route YouTube and direct links separately and fall back to Lampa', async ()=>{
    const Player = {play:vi.fn(), playlist:vi.fn()}
    const OfflinePlayer = {available:()=>true, open:vi.fn().mockResolvedValue(true)}
    const Noty = {show:vi.fn()}
    let menu
    const trailers = load('components/full/start/trailers.js', {
        OfflinePlayer, Player, Noty, encodeURIComponent,
        Lang:{translate:key=>key},
        Storage:{field:key=>key === 'tmdb_lang' ? 'en' : 'android'},
        Select:{show:options=>{menu = options}},
        Utils:{parseTime:()=>({full:'2026'}), shortText:value=>value},
        window:{lampa_settings:{disable_features:{}}}
    })
    trailers.onCreate.call({
        toggle(){},
        html:{find:()=>({on:(_,open)=>open()})},
        data:{movie:{},videos:{results:[
            {key:'abcdefghijk',name:'YouTube',iso_639_1:'en',published_at:'2026-11-01'},
            {name:'Direct',iso_639_1:'en',youtube:false,url:'https://example.com/trailer.mp4',published_at:'2026-10-01'}
        ]}}
    })
    menu.onSelect(menu.items[0])
    expect(OfflinePlayer.open).toHaveBeenCalledWith(expect.objectContaining({
        url:'https://www.youtube.com/watch?v=abcdefghijk'
    }), true)
    OfflinePlayer.open.mockResolvedValueOnce(false)
    menu.onSelect(menu.items[1])
    expect(OfflinePlayer.open).toHaveBeenLastCalledWith(expect.objectContaining({
        url:'https://example.com/trailer.mp4'
    }), false)
    await new Promise(resolve=>setTimeout(resolve, 0))
    expect(Player.play).toHaveBeenCalledWith(expect.objectContaining({launch_player:'inner'}))
    expect(Noty.show).toHaveBeenCalledTimes(1)
})
