import os
import unittest
import tempfile
import tkinter as tk
from pathlib import Path
from unittest.mock import patch
import numpy as np
import cv2 as cv
import soundfile as sf
from project import parse,select,produce,validate,SCRIPT
from timeline import FPS,RATE,STEP,DIAGRAMS,assemble,events
from narration import chunks,console
from render import frames,background,footage
from stock import permitted
from studio import Studio

class TestStudio(unittest.TestCase):
    def test_project(self):
        rows=parse(SCRIPT.read_text(encoding="utf-8"))
        self.assertEqual(len(rows),64)
        self.assertFalse(validate(rows))
        for i,s in enumerate(rows,1):
            p,_=footage(dict(key=s['asset'],scene=i,original=True))
            if p:self.assertTrue(p.exists())

    def test_parser(self):
        with self.assertRaises(ValueError):parse(' ')
        with self.assertRaises(ValueError):parse('A TODO here.')
        self.assertEqual(len(parse('One. Two.\nThree.')),2)
        sentence=' '.join(['suspended']*300)
        self.assertEqual(' '.join(chunks(sentence)),sentence)

    def test_select(self):
        rows=parse("Lava forms a crust.\nQuantum entanglement.")
        select(rows,Path('.'),False,console)
        self.assertTrue(rows[0]['asset'].startswith('lava'))
        self.assertEqual(rows[1]['asset'],'card')
        self.assertFalse(permitted('file:///etc/hosts'))
        self.assertFalse(permitted('https://commons.wikimedia.org.example.org/'))

    def test_graphics(self):
        for key in DIAGRAMS:
            shot=dict(key=key,frames=96,scene=1,caption='Signals')
            frame=next(frames(shot,640,360,background(640,360)))
            self.assertEqual(frame.shape,(360,640,3))

    def test_failure_fallback(self):
        with tempfile.TemporaryDirectory() as d,patch('project.commons',side_effect=OSError()):
            scenes=select(parse('The forest canopy.'),Path(d),True,console)
            self.assertNotEqual(scenes[0]['asset'],'auto')

    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            def synthetic(rows,*args,**kwargs):
                wave=folder/'test.wav'
                sf.write(wave,np.sin(np.arange(RATE*2)*.11)*.1,RATE)
                for s in rows:s['clips']=[(s['text'],wave,RATE*2)]
            with patch('project.speak',synthetic):
                file=produce('The lava flows.\nA changing rhythm.',folder,width=960)
            reader=cv.VideoCapture(str(file))
            self.assertTrue(reader.isOpened())
            self.assertTrue(reader.read()[0])
            self.assertAlmostEqual(reader.get(cv.CAP_PROP_FRAME_COUNT)*STEP,sf.info(folder/'mix.wav').frames)
            reader.release()
            self.assertIn('changing rhythm', (folder/'subtitles.srt').read_text())
    @unittest.skipUnless(os.name=='nt' or os.environ.get('DISPLAY'),'Requires Tk display')
    def test_gui(self):
        root=tk.Tk()
        try:
            app=Studio(root)
            root.update()
            self.assertEqual(app.voice.get(),'bm_george')
            self.assertEqual(len(parse(app.text())),64)
            app.load('One.\nTwo.','test',False)
            app.split()
            self.assertTrue(app.text().startswith('auto|'))
        finally:root.destroy()
