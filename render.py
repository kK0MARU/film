"""Frame streaming with bounded RAM. No external shell or GPU required."""
import json
from narration import console
import subprocess
import os
from pathlib import Path
import cv2 as cv
import numpy as np
import imageio_ffmpeg
from artwork import Art,graphic,background,GOLD,ICE,BONE,ease
from timeline import FPS,ASSETS,DIAGRAMS,HOME

FF=imageio_ffmpeg.get_ffmpeg_exe()
cv.setNumThreads(max(1,min(3,(os.cpu_count() or 2)//2)))
FALLBACK={'hero':'insect1','cross':'island4','legacy4':'roots2','legacy3':'lava4','legacy2':'island3','legacy1':'island1'}
TAGS={1:('H A W A I I    I S L A N D','Illustrated reconstruction'),
      6:('I    /    O R I G I N S','A river of rock'),13:('ʻ Ō H I A   L E H U A','Metrosideros polymorpha'),
      19:('I I    /    T H E   I N S E C T','A life underground'),20:('C A V E   P L A N T H O P P E R','Oliarus polyphemus'),
      29:('I I I    /    T H E   S I G N A L','Listening to a root'),
      32:('H O C H   &   H O W A R T H    /    1 9 9 3','Courtship observations'),
      42:('I V    /    V A R I A T I O N','The songs of different caves'),
      48:('W E S S E L   E T   A L .    /    2 0 1 3','Hawaiian cave populations'),
      53:('V    /    I S O L A T I O N','The first arrivals')}
ARCHIVE={7:('lava1',3,29),8:('lava2',6,18),9:('lava3',0,10),12:('island2',2,10)}
def footage(s):
    if s.get('file'):return Path(s['file']),0
    key=s['key']
    if key in DIAGRAMS:return None,0
    if s.get('original') and s.get('scene') in ARCHIVE:
        expected,index,offset=ARCHIVE[s['scene']]
        p=HOME/'.stock'/f'stock{index}.mp4'
        if key==expected and p.is_file():return p,offset
    p=ASSETS/(key+'.jpg')
    if not p.exists() and key in FALLBACK:p=ASSETS/(FALLBACK[key]+'.jpg')
    if not p.exists():raise ValueError(f'Нет материала {key}')
    return p,0

def still(p):
    data=cv.imdecode(np.fromfile(p,dtype=np.uint8),cv.IMREAD_COLOR)
    if data is None:raise ValueError(f'Не читается {p.name}')
    im=cv.cvtColor(data,cv.COLOR_BGR2RGB)
    x=np.arange(256,dtype=np.float32)
    lut=np.stack([x*1.03-3,x*1.015,x*.97+5],axis=1).clip(0,255).astype('uint8').reshape(256,1,3)
    return cv.LUT(im,lut)

def pan(im,w,h,f,key,idx):
    ih,iw=im.shape[:2]
    v=f if idx%3 else 1-f
    zoom=1.025+.141*v
    scale=max(w/iw,h/ih)*zoom
    anchor=.25+.5*f if idx%2 else .75-.5*f
    if key=='hero':anchor=.025+.14*v
    dx=-(iw*scale-w)*anchor
    dy=-(ih*scale-h)*(.39+.22*v)
    mat=np.array(((scale,0,dx),(0,scale,dy)),dtype=np.float32)
    return cv.warpAffine(im,mat,(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)

def frames(s,w,h,base):
    n=s['frames']
    key,idx=s['key'],s.get('scene') or 0
    p,skip=footage(s)
    video=p and p.suffix.lower() in ('.mp4','.mov','.mkv','.webm','.avi')
    cap=None
    if video:
        cap=cv.VideoCapture(str(p))
        if not cap.isOpened():raise ValueError(f'Не читается {p.name}')
        fps=cap.get(cv.CAP_PROP_FPS) or FPS
        origin=round(skip*fps)
        cap.set(cv.CAP_PROP_POS_FRAMES,origin)
        last=-1
    elif p:im=still(p)
    inserts={2:"island4",3:"pair3",11:"roots4",14:"legacy2",16:"island3",22:"legacy3",25:"detail2",30:"lab1",32:"pair1",38:"insect2",42:"legacy1",47:"pair2",51:"field1",52:"legacy4",57:"roots3",60:"lab4",62:"roots3"}
    insert=None
    if p and not video and s.get("original") and idx in inserts and not s.get("file"):
        expected=(HOME/"project"/"duet.txt").read_text(encoding="utf-8").splitlines()[idx-1].partition("|")[0]
        if key==expected:insert=still(footage(dict(key=inserts[idx]))[0])
    try:
        for i in range(n):
            t=i/FPS
            f=i/max(1,n-1)
            if not p:
                frame=base.copy()
                graphic(frame,s,t)
            elif video:
                target=int(t*fps)
                while last<target:
                    ok,bgr=cap.read()
                    if not ok:
                        cap.set(cv.CAP_PROP_POS_FRAMES,origin)
                        ok,bgr=cap.read()
                        if not ok:raise ValueError(f'Короткий или повреждённый файл {p.name}')
                    last+=1
                sh,sw=bgr.shape[:2]
                rh,rw=min(sh,sw*9//16),min(sw,sh*16//9)
                y,x=(sh-rh)//2,(sw-rw)//2
                frame=cv.cvtColor(cv.resize(bgr[y:y+rh,x:x+rw],(w,h)),cv.COLOR_BGR2RGB)
                if skip:
                    roi=frame[int(.065*h):int(.134*h),int(.047*w):int(.285*w)]
                    cv.convertScaleAbs(roi,roi,alpha=.33)
                    Art(frame).label('USGS   /   KĪLAUEA',316,107,27,1,BONE)
            else:
                if insert is not None and f>.56:
                    frame=pan(insert,w,h,(f-.56)/.44,inserts[idx],idx+1)
                else:
                    frame=pan(im,w,h,f/.56 if insert is not None else f,key,idx)
                if s.get('original') and idx in TAGS:
                    alpha=ease((t-.35)/.8)*ease((min(6.6,n/FPS)-t)/.8)
                    if alpha:
                        top=int(h*.58)
                        roi=frame[top:]
                        factor=np.linspace(1,1-.87*alpha,len(roi),dtype=np.float32)
                        cv.multiply(roi,np.broadcast_to(factor[:,None,None],roi.shape).copy(),roi,dtype=cv.CV_8U)
                        a=Art(frame)
                        head,sub=TAGS[idx]
                        a.label(head,139,728,25,1,GOLD,alpha,'left')
                        a.label(sub,136,798,61,2,BONE,alpha,'left')
            yield frame
    finally:
        if cap is not None:cap.release()

def render(shots,out,w=1920,report=console,title='Film Studio'):
    h=w*9//16
    base=background(w,h)
    tmp=out/'video.partial.mp4'
    cmd=[FF,'-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-framerate',str(FPS),'-i','pipe:0',
         '-i',str(out/'mix.wav'),'-i',str(out/'subtitles.srt'),'-map','0:v','-map','1:a','-map','2:s',
         '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
         '-c:v','libx264','-preset','veryfast','-threads',str(min(6,os.cpu_count() or 2)),'-crf','17' if w==1920 else '21',
         '-c:a','aac','-ar','48000','-b:a','192k','-c:s','mov_text','-metadata:s:s:0','language=eng','-metadata:s:a:0','language=eng',
         '-metadata','title='+title,'-movflags','+faststart',str(tmp)]
    prev=None
    with (out/'encoder.log').open('wb') as log:
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=log)
        try:
            for j,s in enumerate(shots):
                report(f"Монтаж {j+1}/{len(shots)} · {s['key']}")
                for i,img in enumerate(frames(s,w,h,base)):
                    if i<14:
                        alpha=ease(i/14)
                        if prev is None:cv.convertScaleAbs(img,img,alpha=alpha)
                        else:cv.addWeighted(img,alpha,prev,1-alpha,0,img)
                    if j==len(shots)-1 and s['frames']-i<26:
                        cv.convertScaleAbs(img,img,alpha=ease((s['frames']-i-1)/25))
                    proc.stdin.write(memoryview(img))
                prev=img
            proc.stdin.close()
            if proc.wait():raise RuntimeError('FFmpeg: '+(out/'encoder.log').read_text(errors='replace')[-1000:])
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    tmp.replace(out/'film.mp4')
