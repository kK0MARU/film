"""Film Studio 0.2 — Windows desktop editor and one-click renderer."""
import os
from pathlib import Path
import queue
import re
import subprocess
import threading
import traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from narration import HOME, VOICES
from project import SCRIPT, parse, validate, destination, produce

class Studio:
    def __init__(self,root):
        self.root=root
        self.events=queue.Queue()
        self.buttons=[]
        self.latest=None
        self.music=None
        self.busy=False
        root.title('Film Studio 0.2  •  Документальный монтаж')
        root.geometry('1040x740')
        root.minsize(890,610)
        root.configure(bg='#10191f')
        style=ttk.Style()
        style.theme_use('clam')
        style.configure('TButton',padding=(11,8),font=('Segoe UI',10))
        style.configure('Gold.TButton',background='#edc086',foreground='#102126',font=('Segoe UI',11,'bold'))
        style.map('Gold.TButton',background=[('active','#ffdaa6')])
        style.configure('TCheckbutton',background='#10191f',foreground='#e3eceb',font=('Segoe UI',10))
        style.map('TCheckbutton',background=[('active','#20323d')])
        style.configure('Horizontal.TProgressbar',background='#70c9b8',troughcolor='#293b45')
        def row():
            f=tk.Frame(root,bg='#10191f')
            f.pack(fill='x',padx=22,pady=6)
            return f
        def label(parent,text,size,fg='#edf4ed'):
            w=tk.Label(parent,text=text,bg='#10191f',fg=fg,font=('Segoe UI',size))
            w.pack(side='left',padx=(0,12))
            return w
        def button(parent,name,cmd,gold=False):
            b=ttk.Button(parent,text=name,command=cmd,style='Gold.TButton' if gold else 'TButton')
            b.pack(side='left',padx=(0,7))
            self.buttons.append(b)
        f=row()
        label(f,'Film Studio',22,'#edc086')
        self.name=label(f,'',13)
        f=row()
        button(f,'Фильм',self.reset)
        button(f,'Новый',lambda:self.load('','Новый сценарий',False))
        button(f,'Открыть',self.open)
        button(f,'Сохранить',self.save)
        button(f,'Кадр из файла',self.replace)
        button(f,'Проверить',self.check)
        button(f,'Разбить на сцены',self.split)
        f=row()
        label(f,'Английский текст. Каждая строка задаёт сцену. Метка перед | выбирает кадр. Без метки работает автоподбор.',10,'#a5bac4')
        area=tk.Frame(root,bg='#172730')
        area.pack(fill='both',expand=True,padx=22,pady=4)
        self.editor=tk.Text(area,wrap='word',undo=True,padx=18,pady=14,spacing3=9,relief='flat',height=10,
                            bg='#192932',fg='#eff3ee',insertbackground='#ffdcb0',font=('Segoe UI',12))
        scroll=ttk.Scrollbar(area,command=self.editor.yview)
        scroll.pack(side='right',fill='y')
        self.editor.config(yscrollcommand=scroll.set)
        self.editor.pack(fill='both',expand=True)
        self.voice=tk.StringVar(value='bm_george')
        self.mode=tk.StringVar(value='1080p')
        self.score=tk.BooleanVar(value=True)
        self.effects=tk.BooleanVar(value=True)
        self.online=tk.BooleanVar(value=False)
        self.doc=tk.BooleanVar(value=True)
        f=row()
        label(f,'Диктор',10)
        ttk.Combobox(f,textvariable=self.voice,values=VOICES,width=14,state='readonly').pack(side='left',padx=(0,18))
        label(f,'Видео',10)
        ttk.Combobox(f,textvariable=self.mode,values=('1080p','540p'),width=8,state='readonly').pack(side='left',padx=(0,16))
        for name,var in [('Музыка',self.score),('Эффекты',self.effects),('Титры Duet',self.doc)]:
            ttk.Checkbutton(f,text=name,variable=var).pack(side='left',padx=(0,12))
        button(f,'Моя музыка',self.pick_music)
        f=row()
        ttk.Checkbutton(f,text='Искать фото CC0 в Wikimedia Commons для новых сцен (в сеть уходят ключевые слова)',variable=self.online).pack(side='left')
        f=row()
        button(f,'Собрать фильм MP4',self.launch,True)
        button(f,'Только WAV',lambda:self.launch(True))
        button(f,'Открыть результат',self.show)
        button(f,'Папка экспорта',lambda:self.show(True))
        f=row()
        self.status=label(f,'Готово',10,'#91d5c6')
        self.progress=ttk.Progressbar(root,maximum=100)
        self.progress.pack(fill='x',padx=22,pady=(0,18))
        self.reset()
        root.after(100,self.poll)
        root.protocol('WM_DELETE_WINDOW',self.close)

    def close(self):
        if self.busy:
            messagebox.showinfo('Film Studio','Монтаж продолжается. Дождитесь окончания экспорта.')
        else:self.root.destroy()

    def load(self,body,name,doc):
        if self.editor.edit_modified() and not messagebox.askyesno('Film Studio','Заменить несохранённый текст?'):return
        self.doc.set(doc)
        self.name.config(text=name)
        self.editor.delete('1.0','end')
        self.editor.insert('1.0',body)
        self.editor.edit_reset()
        self.editor.edit_modified(False)
        self.editor.see('1.0')

    def reset(self):
        self.load(SCRIPT.read_text(encoding='utf-8'),'A Duet in the Dark',True)

    def text(self):
        return self.editor.get('1.0','end-1c').strip()

    def open(self):
        p=filedialog.askopenfilename(filetypes=[('Сценарий','*.txt')])
        if p:
            try:self.load(Path(p).read_text(encoding='utf-8-sig'),Path(p).name,Path(p)==SCRIPT)
            except Exception as e:messagebox.showerror('Открытие',str(e))

    def save(self):
        p=filedialog.asksaveasfilename(defaultextension='.txt',filetypes=[('Сценарий','*.txt')])
        if p:
            if Path(p).resolve()==SCRIPT.resolve():
                messagebox.showinfo('Film Studio','Сохраните копию под другим именем, чтобы сохранить оригинальную раскадровку.')
                return
            Path(p).write_text(self.text(),encoding='utf-8')
            self.editor.edit_modified(False)

    def replace(self):
        p=filedialog.askopenfilename(filetypes=[('Кадр','*.jpg *.jpeg *.png *.webp *.mp4 *.mov *.mkv *.avi *.webm')])
        if p:
            start=self.editor.index('insert linestart')
            text=self.editor.get(start,'insert lineend').split('|')[-1]
            self.editor.delete(start,'insert lineend')
            self.editor.insert(start,'file:'+p+'|'+text)

    def pick_music(self):
        p=filedialog.askopenfilename(filetypes=[('Аудио','*.mp3 *.wav *.ogg *.flac *.m4a')])
        self.music=p or None
        self.status.config(text='Музыка · '+(Path(p).name if p else 'оригинальная партитура'))

    def check(self):
        try:
            scenes=parse(self.text())
            warnings=validate(scenes)
            count=sum(len(s['text'].split()) for s in scenes)
            messagebox.showinfo('Проверка',f'{len(scenes)} сцен · {count} слов\n'+('\n'.join(warnings[:10]) or 'Формат проверен. Факты требуют отдельной проверки.'))
        except Exception as e:messagebox.showerror('Сценарий',str(e))

    def split(self):
        try:
            rows=parse(self.text())
            self.editor.delete('1.0','end')
            self.editor.insert('1.0','\n'.join(s['asset']+'|'+s['text'] for s in rows))
        except Exception as e:messagebox.showerror('Сценарий',str(e))

    def show(self,folder=False):
        target=self.latest
        if folder:target=target.parent if target else HOME/'output'
        if not target or not target.exists():
            messagebox.showinfo('Film Studio','Экспорт пока не завершён.')
            return
        if os.name=='nt':os.startfile(str(target))
        else:subprocess.Popen(['xdg-open',str(target)])

    def launch(self,wav=False):
        if self.busy:return
        args=dict(text=self.text(),out=destination(),voice=self.voice.get(),width=1920 if self.mode.get()=='1080p' else 960,
                  online=self.online.get(),documentary=self.doc.get(),sound=self.score.get(),fx=self.effects.get(),
                  music=self.music,audio_only=wav,report=lambda s:self.events.put(('report',s)))
        self.busy=True
        for b in self.buttons:b.config(state='disabled')
        self.status.config(text='Подготовка проекта…')
        self.progress['value']=0
        def work():
            try:self.events.put(('done',produce(**args)))
            except Exception:self.events.put(('error',traceback.format_exc()))
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        while not self.events.empty():
            kind,data=self.events.get_nowait()
            if kind=='report':
                self.status.config(text=data[:103])
                match=re.search(r'(\d+)/(\d+)',data)
                if match:
                    part=int(match[1])/int(match[2])
                    self.progress['value']=35+65*part if data.startswith('Монтаж') else 35*part
                continue
            self.busy=False
            for b in self.buttons:b.config(state='normal')
            if kind=='done':
                self.latest=data
                self.progress['value']=100
                self.status.config(text='Готово  ·  '+data.parent.name+'  /  '+data.name)
            else:
                self.status.config(text='Ошибка экспорта')
                messagebox.showerror('Film Studio',data[-1400:])
        self.root.after(120,self.poll)

if __name__=='__main__':
    root=tk.Tk()
    app=Studio(root)
    root.mainloop()
