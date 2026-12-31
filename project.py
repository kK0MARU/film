"""Film Studio project format. Each scene is plain English, with an optional visual cue."""
import argparse
import datetime
import json
from narration import console
import re
import textwrap
import subprocess
from collections import Counter
from pathlib import Path
from narration import chunks, speak, HOME
from stock import commons, MEDIA
from timeline import assemble, mix, ASSETS, DIAGRAMS
from render import render, footage, FF, ARCHIVE, FALLBACK

SCRIPT=HOME/'project'/'duet.txt'
CATALOG={
    'roots1 roots4 lava4':'tunnel tunnels tube tubes cave caves cavern dark darkness underground roof ceiling stone',
    'roots2 roots3':'water drop roots root ground strand living hanging drop',
    'forest1 forest2 forest3 island3':'forest flower trees tree rainforest canopy ohia green wood plants leaves',
    'island1 island2 field1 field4':'hawaii island volcano islands coast ocean dawn dusk sunset hawaiian',
    'lava1 lava2 lava3 field2':'lava eruption hot crust molten volcanic rock basalt river flow',
    'insect1 insect2 insect3 insect4':'insect insectos planthopper insect insects legs eyes animal animals blind female male mate',
    'lab1 lab2 lab3 lab4':'researchers recordings signal recording microscope scientists research science samples laboratory',
    'forest4':'droplet drops cave water puddle splash ripples'
}
STOP=set('how what this these about when than where mile that there they their through after into with have been were during does many some away those could would every which might very only once again from them your more most even long just down beneath above same come first much called people before other under near across between world while over years today small never takes look here like'.split())

def keywords(text):
    return [s.lower() for s in re.findall(r"[A-Za-z]{4,}",text) if s.lower() not in STOP]

def parse(text):
    scenes=[]
    for line in text.splitlines():
        if not line.strip():continue
        asset,sep,body=line.strip().partition('|')
        if not sep:asset,body='auto',asset
        asset=asset.strip() or 'auto'
        if asset not in DIAGRAMS|{'auto'} and not asset.startswith(('file:','find:')) and asset not in FALLBACK and not re.fullmatch('[a-z]+[1-4]',asset):
            raise ValueError(f'Некорректный ключ кадра {asset}')
        if len(asset)>5 and asset.startswith(('file:','find:')) and '|' in asset:raise ValueError(asset)
        parts=list(chunks(body))
        group=[]
        for part in parts:
            if group and len(' '.join(group+[part]).split())>34 and asset=='auto':
                scenes.append(dict(asset=asset,text=' '.join(group)))
                group=[]
            group.append(part)
        scenes.append(dict(asset=asset,text=' '.join(group)))
    if not scenes:raise ValueError('Введите английский текст')
    for s in scenes:
        if not re.search('[a-zA-Z]',s['text']):raise ValueError('Нужен английский текст')
    return scenes

def validate(scenes):
    warnings=[]
    seen=set()
    for i,scene in enumerate(scenes,1):
        a=scene['asset']
        if a.startswith('file:'):
            p=Path(a[5:])
            if not p.is_file() or p.suffix.lower() not in {'.png','.jpg','.jpeg','.webp','.mp4','.mov','.avi','.webm','.mkv'}:
                raise ValueError(f'Проверьте файл сцены {i}')
        elif a not in DIAGRAMS and a!='auto' and not a.startswith('find:'):
            footage(dict(key=a))
        if scene['text'] in seen:warnings.append(f'{i} · повтор текста')
        if scene['text'][-1] not in '.?!…”"':warnings.append(f'{i} · нет точки в конце')
        seen.add(scene['text'])
    return warnings

def select(scenes,out,online,report):
    seen=set()
    uses=Counter()
    for i,s in enumerate(scenes):
        key=s['asset']
        if key.startswith('file:'):
            s['file']=str(Path(key[5:]).resolve())
            s['asset']='manual'
            s['source']={'type':'manual','name':Path(s['file']).name}
            continue
        if key!='auto' and not key.startswith('find:'):continue
        words=keywords(s['text'])
        q=key[5:].strip() if key.startswith('find:') else ' '.join(dict.fromkeys(words[:3]))
        if online and q:
            report(f'Wikimedia Commons · {i+1}/{len(scenes)}')
            folder=out/'media'
            folder.mkdir(exist_ok=True)
            try:
                match=commons(q[:90],folder,seen)
            except (OSError,ValueError,KeyError,TypeError) as err:
                report('Поиск недоступен · '+str(err)[:80])
                match=None
            if match:
                file,source=match
                s.update(asset='commons',file=str(file.resolve()),source=source)
                continue
        scores={}
        for names,tags in CATALOG.items():
            score=len(set(words)&set(tags.split()))
            if score:
                for name in names.split():scores[name]=score*5-uses[name]*.4-(i>0 and scenes[i-1]['asset']==name)*4
        if scores:
            choice=max(scores,key=scores.get)
            s['asset']=choice
            uses[choice]+=1
        else:
            s.update(asset='card',caption=' '.join(q.split()[:4]).title()[:39] or ' '.join(s['text'].split()[:4])[:39])
            report(f'Сцена {i+1} · графическая заставка')
    return scenes

def produce(text,out,voice='bm_george',width=1920,online=False,documentary=False,
            sound=True,fx=True,audio_only=False,report=console,music=None):
    out=Path(out).resolve()
    scenes=parse(text)
    warnings=validate(scenes)
    if documentary and len(scenes)!=len(parse(SCRIPT.read_text(encoding='utf-8'))):
        documentary=False
        warnings.append('Структура изменилась. Автотитры фильма отключены.')
    for warning in warnings:report(warning)
    out.mkdir(parents=True,exist_ok=True)
    (out/'script.txt').write_text(text,encoding='utf-8')
    if not audio_only:select(scenes,out,online,report)
    speak(scenes,voice,report)
    shots=assemble(scenes,out,documentary)
    for shot in shots:
        shot['original']=documentary
        if shot['scene']:
            scene=scenes[shot['scene']-1]
            for k in ('file','caption','text','source'):
                if k in scene:shot[k]=scene[k]
        if not audio_only:
            path,skip=footage(shot)
            if skip:
                ident=ARCHIVE[shot['scene']][1]
                shot['source']={'page':'https://www.usgs.gov/media/videos/'+MEDIA[ident][2],'license':'Public Domain','offset':skip}
            elif path:
                shot.setdefault('source',{'type':'Generated illustration','asset':path.name})
            else:shot['source']={'type':'Original animation'}
    manifest=dict(fps=24,width=width,voice=voice,warnings=warnings,shots=shots)
    (out/'timeline.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    if audio_only:return out/'narration.wav'
    custom=None
    if music and sound:
        custom=out/'music.wav'
        subprocess.run([FF,'-v','error','-y','-i',str(music),'-vn','-ar','24000','-ac','2',str(custom)],check=True)
    report('Сведение звука')
    mix(shots,out,sound,fx,custom)
    render(shots,out,width,report,'A Duet in the Dark' if documentary else 'Film Studio')
    return out/'film.mp4'

def destination():
    return HOME/'output'/datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S_%f')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--script',type=Path)
    p.add_argument('--out',type=Path,default=destination())
    p.add_argument('--voice',default='bm_george')
    p.add_argument('--preview',action='store_true')
    p.add_argument('--online',action='store_true')
    p.add_argument('--silent-score',action='store_true')
    p.add_argument('--wav',action='store_true')
    args=p.parse_args()
    file=args.script or SCRIPT
    print(produce(file.read_text(encoding='utf-8-sig'),args.out,args.voice,
                  960 if args.preview else 1920,args.online,file.resolve()==SCRIPT.resolve(),
                  sound=not args.silent_score,audio_only=args.wav))
