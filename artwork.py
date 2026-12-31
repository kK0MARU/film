"""Vector motion art, in 1920 × 1080 design coordinates. RGB throughout."""
import os
from functools import lru_cache
from math import sin, cos, pi
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from timeline import FPS,events

GOLD=(244,192,119)
ICE=(122,213,208)
BONE=(248,241,222)
MUTE=(146,174,179)

def clamp(a):
    return min(1,max(0,a))

def ease(a):
    a=clamp(a)
    return a*a*(3-2*a)

@lru_cache(40)
def font(size,kind):
    win=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    paths=[win/('georgia.ttf','arial.ttf','georgiai.ttf')[kind],
           Path('/usr/share/fonts/truetype/liberation')/('LiberationSerif-Regular.ttf','LiberationSans-Regular.ttf','LiberationSerif-Italic.ttf')[kind]]
    for path in paths:
        if path.exists():return ImageFont.truetype(str(path),size)
    return ImageFont.load_default(size=size)

@lru_cache(100)
def stamp(text,size,kind,colour):
    f=font(size,kind)
    l,t,r,b=f.getbbox(text)
    im=Image.new('RGBA',(r-l+16,b-t+16))
    d=ImageDraw.Draw(im)
    d.text((8-l,8-t),text,font=f,fill=colour,stroke_width=1,stroke_fill=(0,0,0,75))
    a=np.asarray(im).astype(np.float32)
    return a[:,:,:3],a[:,:,3:]/255

class Art:
    def __init__(self,img):
        self.img=img
        self.k=img.shape[1]/1920
    def label(self,text,x,y,size=32,kind=1,colour=BONE,alpha=1,align='center'):
        if alpha<=0:return
        glyph,mask=stamp(text,max(10,round(size*self.k)),kind,colour)
        h,w=mask.shape[:2]
        x=round(x*self.k)-(w//2 if align=='center' else 0)
        y=round(y*self.k)-h//2
        if x<0 or y<0 or x+w>self.img.shape[1] or y+h>self.img.shape[0]:return
        roi=self.img[y:y+h,x:x+w]
        roi[:]=roi+(glyph-roi)*(mask*alpha)
    def xy(self,x,y):
        return round(x*self.k),round(y*self.k)
    def dot(self,x,y,r,c,width=-1):
        cv.circle(self.img,self.xy(x,y),max(1,round(r*self.k)),c,width,cv.LINE_AA)
    def line(self,pts,col,w=2):
        cv.polylines(self.img,[np.rint(np.array(pts)*self.k).astype('int32')],False,col,max(1,round(w*self.k)),cv.LINE_AA)
    def insect(self,x,y,d,motion,active):
        def p(a,b):return (x+a*d,y+b)
        for i in range(6):
            offset=(-42,-6,32)[i%3]
            phase=motion+(i%2)*pi
            lift=max(0,sin(phase))*14 if motion else 0
            shift=cos(phase)*17 if motion else 0
            self.line([p(offset,-36),p(offset*1.6-12+i//3*12,-61),p(offset*2.15+shift,-lift),p(offset*2.15+shift+10,-lift)],(175,144,107) if i<3 else BONE,3)
        bump=sin(active*38)*3 if active else 0
        for i in range(9):
            pt=p(-74+16*i,-48+bump)
            cv.ellipse(self.img,self.xy(*pt),self.xy(20,12+16*sin(i*.36)),0,0,360,(213+i*4,170+i*7,119+i*10),-1,cv.LINE_AA)
        self.line([p(56,-53),p(88,-72+5*sin(active)),p(120,-75+9*sin(active))],BONE,2)
        self.line([p(54,-50),p(91,-55),p(118,-44+sin(active)*5)],BONE,2)

def background(w,h):
    y,x=np.mgrid[0:h,0:w].astype(np.float32)
    a=np.exp(-((x/w-.50)**2*4+(y/h-.46)**2*6))
    return np.uint8(np.array([3,8,13])+a[:,:,None]*[10,31,34])

def graphic(img,shot,t):
    key=shot['key']
    duration=shot['frames']/FPS
    f=t/duration
    a=Art(img)
    L=a.label
    if key=='card':
        title=shot.get('caption') or 'Film Studio'
        L(title,960,510,min(91,2450//len(title)),0,BONE,ease(t*2))
        for j in range(39):
            x=447+27*j
            dy=6+28*sin(j*pi/38)**2*(1+sin(t*3+j*.47))
            a.line([(x,682-dy),(x,682+dy)],GOLD,3)
        return
    if key=='title':
        fade=ease(t/1.35)*ease((duration-t)/1.1)
        L('H A W A I I     /     B E N E A T H   T H E   F O R E S T',960,343,23,1,GOLD,fade)
        L('A Duet in the Dark',960,499-14*f,142,0,BONE,fade)
        L('How animals communicate in total darkness',960,652,47,2,BONE,fade)
        L('Visual reconstructions and field footage   •   Courtship sounds recreated',960,915,26,1,MUTE,fade)
        return
    if key=='credits':
        L('A Duet in the Dark',960,164,92,0)
        L('R E S E A R C H',960,325,24,1,GOLD)
        L('Hoch & Howarth (1993)    /    Hoch & Wessel (2006)',960,391,37,0)
        L('Wessel et al. (2013)    /    PNAS · 10.1073/pnas.1301657110',960,446,37,0)
        L('Hawaiʻi Volcanoes National Park    /    Lava Tubes',960,502,37,0)
        L('P R O D U C T I O N',960,628,24,1,GOLD)
        L('Volcano footage    /    USGS Hawaiian Volcano Observatory',960,700,34,0)
        L('Illustrated reconstructions    /    AI imagery and animated diagrams',960,751,34,0)
        L('Kokoro · George    /    Original generated score and recreated vibrations',960,803,34,0)
        L('F I L M    S T U D I O',960,956,22,1,ICE)
        return
    titles={'path':'A route through the root','duet':'The courtship duet','walk':'Closing the distance',
            'pulse':'Anatomy of a call','reply':'The reply','call':'The first call','compare':'Two ways to space a call',
            'sites':'Twenty caves','founders':'A small beginning','descendants':'The next generation'}
    L(titles[key],960,183,85,0)
    if key in ('founders','descendants','sites'):
        if key=='sites':
            for j in range(20):
                v=ease(t*2.1-j*.24)
                if v:
                    x=460+j%5*250
                    y=368+j//5*124
                    a.dot(x,y,40*v,(22,57,62))
                    a.dot(x,y,40*v,ICE,2)
                    L(f'{j+1:02}',x,y,29,1,BONE,v)
            L('Study sample   /   Wessel et al., 2013',960,885,32,1,GOLD)
            return
        cols=(GOLD,ICE,(209,129,117),BONE)
        sample=[0,0,1,0,2] if shot.get('scene')!=56 else [1,3,3,1,1]
        multi=key=='descendants'
        for i in range(5 if multi else 60):
            x=320+i*106 if multi else 295+i%10*52
            y=540 if multi else 400+i//10*55
            a.dot(x,y,15,cols[sample[i%5] if multi else i%4])
        a.line([(860,540),(1050,540),(1030,521)],MUTE,3)
        a.line([(1050,540),(1030,559)],MUTE,3)
        for i in range(60 if multi else 5):
            travel=ease((f-.07)*1.8-i/(160 if multi else 12))
            x=1150+(i%10*52 if multi else i*106)
            y=400+i//10*55 if multi else 540
            if travel:
                a.dot(760+(x-760)*travel,540+(y-540)*travel,travel*(15 if multi else 24),cols[sample[i%5]])
        L('Founders' if multi else 'Source population',530,776,35,0)
        L('New colony' if multi else 'Founders',1374,776,35,0)
        L('Illustrative model   /   Colours represent inherited variation',960,887,26,1,MUTE)
        return
    if key=='path':
        pts=[(960-490*sin(pi*i/199),405+270*i/199) for i in range(200)]
        pts=[(x-300*sin(pi*i/199),y) for i,(x,y) in enumerate(pts)]
        a.line(pts,(124,86,56),17)
        a.line([(x+14,y) for x,y in pts],GOLD,3)
        a.line([(964,405),(1560,395),(1800,325)],(124,86,56),17)
        a.line([(964,675),(1540,708),(1740,699)],(124,86,56),17)
        for i in range(9):a.dot(960,445+i*23,2,MUTE)
        a.dot(*pts[0],14,ICE)
        a.dot(*pts[-1],14,GOLD)
        L('A',1020,350,34,1,ICE)
        L('B',1020,610,34,1,GOLD)
        v=int(199*ease((f-.1)*1.45))
        a.line(pts[:v+1],ICE,5)
        a.dot(*pts[v],10,BONE)
        L('The signal follows connected tissue',960,854,38,2)
        return
    duet=key in ('duet','walk')
    if duet:
        x1,x2=388,1530-(838*ease(f) if key=='walk' else 0)
        a.line([(0,531),(1920,531)],(118,81,54),17)
        a.line([(0,523),(1920,523)],GOLD,2)
        a.insect(x1,520,1,0,t)
        a.insect(x2,520,-1,t*9 if key=='walk' else 0,t+.5)
        L('F E M A L E',x1,353,23,1,GOLD)
        L('M A L E',x2,353,23,1,ICE)
    compare=key=='compare'
    for row in range(2 if compare else 1):
        y=405+285*row if compare else (721 if duet else 561)
        a.line([(245,y),(1675,y)],(65,99,104),2)
        if compare:L(('Continuous','Grouped')[row],960,y-118,33,2)
    if not duet and not compare:
        L({'pulse':'Pulse train','call':'Female','reply':'Male'}[key],960,354,39,2,ICE if key=='reply' else GOLD)
    for begin,side,n,dt in events(shot):
        col=ICE if side else GOLD
        y=(405+285*side if compare else (721 if duet else 561))
        if not compare and any(begin<b<=t for b,_,_,_ in events(shot)):continue
        for i in range(n):
            pos=t-begin-i*dt
            if pos<0:continue
            if duet and pos<.67:
                x=x1+(x2-x1)*(1-pos/.67 if side else pos/.67)
                a.dot(x,528,9,col)
                a.dot(x,528,18,col,1)
            offset=(0 if begin<duration*.7 else 8) if compare else 0
            x=274+(i+offset)*1370/((16 if compare else n)-1)
            if compare and side:x=274+i*74+(825 if offset else 0)
            height=(62 if duet else 86)*sin(pi*(i+offset+1)/((16 if compare else n)+1))**.45
            pts=[(x+j*2,y+sin(j*1.9)*height*(1-abs(j)/17)) for j in range(-16,17)]
            a.line(pts,col,3)
    L('RECONSTRUCTION     /     Illustrative timing and sound',960,885,26,1,MUTE)
