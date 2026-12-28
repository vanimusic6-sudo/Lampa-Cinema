"""Map every launcher alias and splash to the existing Pcore assets and native vector glyph."""
from pathlib import Path
import sys,shutil
root = Path(sys.argv[1])
tv = (root/'app/src/main/java/com/nuvio/tv').is_dir()
res = root/('app/src/main/res' if tv else 'composeApp/src/androidMain/res')
art=res/'drawable-nodpi'
mark = Path(__file__).with_name('pcore_mark.webp')
if not (art/'pcore_mark.webp').exists(): shutil.copyfile(mark,art/'pcore_mark.webp')
palette = dict(arctic_blue='6384B2',emerald='498975',rose_gold='C77886',copper='CA844D',graphite='9599A3')
ns='xmlns:android="http://schemas.android.com/apk/res/android"'
glyph = 'M170,155 Q170,145 180,145 H280 C376,145 376,292 280,292 H223 V353 Q223,360 216,360 H177 Q170,360 170,353 Z M223,188 V247 H270 C307,247 307,188 270,188 Z'
def vector(color='F6F0E8',tight=False):
    group='android:translateX="-133" android:translateY="-124"' if tight else ''
    n=256 if tight else 512
    return f'''<vector {ns} android:width="108dp" android:height="108dp" android:viewportWidth="{n}" android:viewportHeight="{n}">
    <group {group}><path android:fillColor="#{color}" android:fillType="evenOdd" android:pathData="{glyph}"/></group>
</vector>'''
def layer(asset, tint):
    return f'''<layer-list {ns}>
    <item><bitmap android:src="@drawable/{asset}" android:gravity="fill"/></item>
    <item><shape android:shape="rectangle"><gradient android:angle="270"
        android:startColor="#79{tint}" android:endColor="#18{tint}"/></shape></item>
</layer-list>'''
def replace(src,target):
    if src.suffix!='.webp': src.unlink()
    shutil.copyfile(target,src.with_suffix('.webp'))
def symbol(src,tight):
    src.unlink()
    src.with_suffix('.xml').write_text(vector(tight=tight))
for path in art.glob('app_logo_wordmark*.png'): symbol(path, True)
for path in art.glob('ic_splash_logo*.webp'): symbol(path,False)
if tv:
    symbol(art/'app_logo_mark.png',False)
    for folder in (art,res/'drawable'):
        for path in folder.glob('tv_banner.png'): replace(path,art/'pcore_banner.webp')
    for path in (res/'drawable').glob('nuvio_text.png'): symbol(path,True)
    symbol(res/'drawable/ic_launcher.png', False)
    for path in res.glob('mipmap-*/banner*.png'): replace(path,art/'pcore_banner.webp')
    for path in res.glob('mipmap-*/ic_launcher*.png'): replace(path,mark)
    manifest=root/'app/src/main/AndroidManifest.xml'
    body=manifest.read_text()
    for option,tint in palette.items():
        key='AppIcon'+''.join(word.capitalize() for word in option.split('_'))
        a=body.index('android:name=".launcher.'+key+'"')
        b=body.index('>',a)
        tag=body[a:b]
        for asset in ('pcore_mark','pcore_banner'):
            alias=asset+'_'+option
            (res/'drawable'/(alias+'.xml')).write_text(layer(asset,tint))
            tag=tag.replace('@drawable/'+asset+'"','@drawable/'+alias+'"')
        body=body[:a]+tag+body[b:]
    manifest.write_text(body)
else:
    shared = root/'composeApp/src/commonMain/composeResources/drawable'
    for path in shared.glob('app_logo_wordmark*.png'): symbol(path,True)
    for path in shared.glob('app_icon_*.png'): replace(path,mark)
    (res/'drawable/pcore_mono.xml').write_text(vector('FFFFFF'))
    for path in res.glob('mipmap-*/ic_launcher*.webp'):
        if path.stem in ('ic_launcher','ic_launcher_round','ic_launcher_foreground'): continue
        path.unlink()
    for option,tint in palette.items():
        alias='ic_launcher_'+option
        legacy=res/'mipmap-nodpi'
        legacy.mkdir(exist_ok=True)
        (legacy/(alias+'.xml')).write_text(layer('pcore_mark',tint))
        (res/'drawable'/(alias+'_foreground.xml')).write_text(layer('pcore_mark',tint))
        xml=res/'mipmap-anydpi-v26'/(alias+'.xml')
        xml.write_text(xml.read_text().replace('@mipmap/ic_launcher_monochrome','@drawable/pcore_mono')
            .replace('@mipmap/'+alias+'_foreground','@drawable/'+alias+'_foreground'))
