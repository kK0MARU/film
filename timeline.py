"""Frame-accurate edit list, speech cues, reconstructed calls, stereo mix."""
from pathlib import Path
import math
import textwrap
import numpy as np
import soundfile as sf
from narration import RATE, HOME

FPS=24
STEP=RATE//FPS
ASSETS=HOME/'assets'
DIAGRAMS={'card','duet','call','reply','walk','pulse','compare','path','sites','founders','descendants','title','credits'}

def clock(samples):
    ms=round(samples*1000/RATE)
    s,ms=divmod(ms,1000)
    m,s=divmod(s,60)
    h,m=divmod(m,60)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def captions(line,a,start):
    # Split long sentences near a local quiet point, using proportional timing as a guide.
    words=line.split()
    groups=[]
    while words:
        group=[]
        while words and (not group or len(' '.join(group+[words[0]]))<=74):
            group.append(words.pop(0))
        if 0<len(words)<4 and len(group)>6:
            words=group[-3:]+words
            group=group[:-3]
        groups.append(' '.join(group))
    count=0
    prev=0
    for i,group in enumerate(groups):
        count+=len(group)+1
        end=len(a)
        if i+1<len(groups):
            pos=int(len(a)*count/(len(line)+1))
            radius=min(int(.36*RATE),len(a)//(5*len(groups)))
            window=a[pos-radius:pos+radius]
            if len(window)>=480:
                levels=np.mean(np.abs(window[:len(window)//240*240].reshape(-1,240)),axis=1)
                end=pos-radius+int(np.argmin(levels))*240+120
            else:
                end=pos
        if len(group)>40:
            points=[j for j,c in enumerate(group) if c==' ']
            at=min(points,key=lambda k:abs(k-len(group)/2)) if points else 0
            if at:group=group[:at]+'\n'+group[at+1:]
        yield start+prev,start+end,group
        prev=end

def assemble(scenes,out,documentary):
    shots=[]
    subs=[]
    cursor=0
    def add(key,frames,scene=None):
        nonlocal cursor
        shots.append(dict(key=key,start=cursor//STEP,frames=frames,scene=scene))
        cursor+=frames*STEP
    with sf.SoundFile(out/'narration.wav','w',samplerate=RATE,channels=1) as track:
        for i,s in enumerate(scenes,1):
            if documentary and i==6:
                add('title',145)
            mark=cursor
            lead=1.35 if i==1 else .27
            pos=cursor+round(lead*RATE)
            for line,path,n in s["clips"]:
                a,r=sf.read(path,dtype='float32')
                if r!=RATE or len(a)!=n:
                    raise ValueError('Speech cache changed')
                # Keep character dynamics but control level shifts between sentences.
                rms=np.sqrt(np.mean(a*a))
                a*=min(.126/max(rms,.0001),.93/max(.001,np.max(np.abs(a))))
                a[:80]*=np.linspace(0,1,80)
                a[-80:]*=np.linspace(1,0,80)
                subs.extend(captions(line,a,pos))
                track.write(np.zeros(pos-track.tell(),np.float32))
                track.write(a)
                pos+=n+round(.32*RATE)
            tail=.39
            if documentary:
                tail+={1:1,5:4.7,34:3,40:1.6,44:2.4,64:4}.get(i,0)
            add(s['asset'],math.ceil((pos+tail*RATE-mark)/STEP),i)
        if documentary:
            add('credits',228)
        track.write(np.zeros(cursor-track.tell(),np.float32))
    with (out/'subtitles.srt').open('w',encoding='utf-8') as f:
        for j,(a,b,txt) in enumerate(subs,1):
            f.write(f"{j}\n{clock(a)} --> {clock(b)}\n{txt}\n\n")
    return shots

def events(shot):
    key=shot['key']
    duration=shot['frames']/FPS
    if key=='compare':
        return [(duration*.23,0,16,.106),(duration*.68,1,8,.106),(duration*.68+1.24,1,8,.106)]
    if key in ('call','reply','pulse'):
        return [(duration*.28,int(key=='reply'),13,.11),(duration-.3-1.6,int(key=='reply'),14,.106)]
    if key=='walk' and shot.get('scene')==64:
        return [(duration-5.0,0,10,.112),(duration-2.55,1,11,.118)]
    if key in ('duet','walk'):
        return [(duration-4.1,0,11,.112),(duration-2.1,1,10,.117)]
    return []

def mix(shots,out,score=True,effects=True,custom=None):
    total=(shots[-1]['start']+shots[-1]['frames'])*STEP
    speech,_=sf.read(out/'narration.wav',dtype='float32')
    mix=np.zeros((total,2),np.float32)
    def bed(path,offset,level,fade):
        a,r=sf.read(path,dtype='float32',always_2d=True)
        if r!=RATE or a.shape[1]>2:
            raise ValueError('Expected 24 kHz mono/stereo')
        n=min(len(a),total-offset)
        if n<1:
            return len(a)
        gain=level/max(.0001,np.sqrt(np.mean(a*a)))
        a=a[:n]*gain
        fade=min(n//2,int(fade*RATE))
        if fade:
            a[:fade]*=np.linspace(0,1,fade)[:,None]
            a[-fade:]*=np.linspace(1,0,fade)[:,None]
        mix[offset:offset+n]+=a
        return len(a)
    if score:
        if custom:
            playlist=[custom]
        else:
            playlist=[ASSETS/(name+'.ogg') for name in ('mist','rock','canopy','time','mist','canopy','dusk')]
        p=0
        j=0
        while p<total:
            size=bed(playlist[j%len(playlist)],p,.019,3)
            if p+size>=total:
                break
            p+=size-min(size//4,3*RATE)
            if not size: raise ValueError('Empty music')
            j+=1
    if effects:
        dry_until=0
        for shot in shots:
            start=shot['start']*STEP
            if shot['key'] in ('roots1','roots2','roots4','legacy3') and start>=dry_until:
                dry_until=start+bed(ASSETS/'drips.ogg',start,.005,2)
            for t,side,count,dt in events(shot):
                # Sonification. No original field recordings are used.
                u=np.arange(int(RATE*.093))/RATE
                hz=148+side*24
                pulse=(np.sin(2*np.pi*hz*u)+.34*np.sin(4*np.pi*hz*u))*np.sin(np.pi*u/u[-1])**2
                for index in range(count):
                    k=start+int((t+index*dt)*RATE)
                    if 0<=k and k+len(u)<total:
                        mix[k:k+len(u)]+=pulse[:,None]*np.array([.14,.074])[::1-2*side]*math.sin(math.pi*(index+1)/(count+1))**.45
    # Short lookahead ducking envelope at 50 Hz.
    blocks=np.abs(speech).reshape(-1,STEP//2).max(1)
    env=np.convolve(np.minimum(1,blocks*22),np.ones(34)/34,mode='same')
    mix*=np.repeat(1-.54*env,STEP//2)[:,None]
    mix+=speech[:,None]
    if total>RATE*3:mix[-RATE:]*=np.linspace(1,0,RATE)[:,None]
    np.tanh(mix,out=mix)
    sf.write(out/'mix.wav',mix,RATE)
