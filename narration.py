"""One spoken sentence per cache entry. Time is tracked in PCM samples."""
import hashlib
import sys
import re
from pathlib import Path
import numpy as np
import soundfile as sf

HOME = Path(__file__).resolve().parent
RATE = 24000
VOICES = ("bm_george","bm_lewis","am_michael","af_heart","bf_emma")
SPEED = .93

def console(message):
    try:
        print(message,flush=True)
    except UnicodeEncodeError:
        print(message.encode(sys.stdout.encoding or 'ascii',errors='replace').decode(sys.stdout.encoding or 'ascii'),flush=True)

def chunks(text):
    text = " ".join(text.split())
    if not text:
        raise ValueError("Пустая сцена")
    if re.search(r'\b(?:TODO|FIXME|TBD)\b|\[\?\?\]', text, re.I):
        raise ValueError("В сценарии осталась черновая пометка")
    for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9“"])', text):
        while len(sentence)>220:
            cut=max(sentence.rfind(c,90,220) for c in (", ","; "," — "))
            cut=cut+1 if cut>0 else sentence.rfind(" ",0,220)
            if cut<=0:
                raise ValueError("Слишком длинное слово")
            yield sentence[:cut].strip()
            sentence=sentence[cut:].strip()
        yield sentence

def speak(scenes, voice="bm_george", report=console, cache=None):
    if voice not in VOICES:
        raise ValueError("Unknown voice")
    cache=Path(cache or HOME/".speech")
    cache.mkdir(parents=True,exist_ok=True)
    model=None
    for i,scene in enumerate(scenes):
        report(f"Озвучка {i+1}/{len(scenes)} · {voice}")
        scene["clips"]=[]
        for phrase in chunks(scene["text"]):
            line=phrase.replace("ʻ","").replace("‘","'").replace("’","'")
            key=hashlib.sha256(f"v2|{voice}|{SPEED}|{line}".encode()).hexdigest()
            path=cache/(key+".wav")
            if not path.exists():
                if model is None:
                    from kokoro_onnx import Kokoro
                    model=Kokoro(str(HOME/"kokoro-v1.0.onnx"),str(HOME/"voices-v1.0.bin"))
                a,r=model.create(line,voice=voice,speed=SPEED,lang="en-gb" if voice.startswith("b") else "en-us")
                if r!=RATE or not len(a) or not np.isfinite(a).all() or np.max(np.abs(a))<.001:
                    raise RuntimeError(f"Bad TTS for {phrase}")
                tmp=path.with_suffix(".tmp.wav")
                sf.write(tmp,a,r)
                tmp.replace(path)
            info=sf.info(path)
            if info.samplerate!=RATE or info.frames<1000:
                raise ValueError(f"Invalid cached file {path}")
            scene["clips"].append((phrase,path,info.frames))
    return scenes

if __name__=="__main__":
    scenes=[dict(text=l.split('|')[-1]) for l in (HOME/'project/duet.txt').read_text(encoding="utf-8").splitlines() if l.strip()]
    speak(scenes)
    print(sum(n for s in scenes for _,_,n in s['clips'])/RATE)
