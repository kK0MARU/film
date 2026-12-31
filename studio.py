import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
import threading, subprocess, traceback
import soundfile as sf
from kokoro_onnx import Kokoro
import imageio_ffmpeg
root=tk.Tk()
root.title("Film Studio - Local narration")
root.geometry("760x540")
voice=tk.StringVar(value="bm_george")
tk.Label(root,text="English narration").pack()
tk.OptionMenu(root,voice,"bm_george","bm_lewis","am_michael","af_heart","bf_emma").pack()
editor=tk.Text(root,height=16,wrap="word")
editor.pack(fill="both",expand=True)
editor.insert("1.0","Deep beneath the forest, a hidden world comes alive. In the darkness, tiny insects communicate through vibrations.")
status=tk.StringVar(value="Ready")
tk.Label(root,textvariable=status).pack()
model=None
def launch(render=False):
    script=editor.get("1.0","end").strip()
    selected=voice.get()
    if not script: return
    folder=filedialog.askdirectory(title="Output folder")
    if not folder: return
    picture=filedialog.askopenfilename(title="Select image",filetypes=[("Images","*.png *.jpg *.jpeg")]) if render else None
    if render and not picture: return
    for b in buttons: b.config(state="disabled")
    status.set("Generating...")
    def work():
        global model
        try:
            if model is None: model=Kokoro("kokoro-v1.0.onnx","voices-v1.0.bin")
            import re, numpy as np
            chunks=re.split(r"(?<=[.!?])\s+",script)
            audio=[]
            for chunk in chunks:
                for i in range(0,len(chunk),350):
                    samples,rate=model.create(chunk[i:i+350],voice=selected,speed=0.95,lang="en-gb" if selected.startswith("b") else "en-us")
                    audio.extend([samples,np.zeros(int(rate*.22),dtype=np.float32)])
            wav=Path(folder)/"narration.wav"
            sf.write(wav,np.concatenate(audio),rate)
            if render:
                subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-y","-loop","1","-i",picture,"-i",str(wav),"-vf","scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2","-c:v","libx264","-preset","veryfast","-tune","stillimage","-pix_fmt","yuv420p","-c:a","aac","-shortest",str(Path(folder)/"film.mp4")],check=True)
            root.after(0,lambda: status.set("Finished: "+folder))
        except Exception:
            err=traceback.format_exc()
            root.after(0,lambda: messagebox.showerror("Error",err))
            root.after(0,lambda: status.set("Failed"))
        finally:
            root.after(0,lambda:[b.config(state="normal") for b in buttons])
    threading.Thread(target=work,daemon=True).start()
buttons=[tk.Button(root,text="Generate WAV",command=launch),tk.Button(root,text="Render image + narration",command=lambda:launch(True))]
for b in buttons:b.pack(pady=5)
root.mainloop()
