import unittest
import csv
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import chdir, redirect_stderr
from io import StringIO
from unittest.mock import patch
import numpy as np
from airframe_core import Controller, pinch_ratio
from main import process, crop, save, gesture, run
from viewfinder import render

R = (.2, .2, .8, .8)


class TestIntegration(unittest.TestCase):
    def test_failed_observation_cannot_finish_capture(self):
        c = Controller()
        for i in range(8):
            c.update(i/10, 2, R)
        for i in range(8, 16):
            c.update(i/10, 0)

        self.assertEqual(process(c, 1.6, None, None).state, 'IDLE')
        self.assertFalse(process(c, 1.7, [], None).capture)

    def test_original_pixels(self):
        a = np.arange(300, dtype=np.uint8).reshape(10,10,3)
        expected = a.copy()
        ui = render(a, [], [], Controller().update(0, 2, R), 30, "VIDEO", None, "", "")
        ui[:] = 0
        np.testing.assert_array_equal(crop(a,R), expected[2:8,2:8])
        with self.assertRaises(ValueError):
            crop(a,(.2,.2,.2,.8))

    def test_write_failure(self):
        with patch('pathlib.Path.write_bytes', side_effect=OSError):
            with self.assertRaises(OSError):
                save('test.png', np.zeros((4,4,3),np.uint8))

    def test_trigger_logged_without_saved_on_io_error(self):
        # Single synthetic frame with an injected capture decision and disk error.
        from airframe_core import Decision
        with (TemporaryDirectory() as tmp, chdir(tmp), redirect_stderr(StringIO()),
            patch('main.cv.VideoCapture') as video,
            patch('main.detector'), patch('main.render') as ui,
            patch('main.process',return_value=Decision('CAPTURED',R,True)),
            patch('main.save',side_effect=OSError('disk full')),
            patch('main.cv.imshow'), patch('main.cv.waitKey',return_value=27),
            patch('main.sleep')
        ):
            video.return_value.get.return_value = 15
            video.return_value.read.return_value = (True,np.zeros((20,20,3),np.uint8))
            run(Namespace(video='test.mp4',light=False,lab=False))
            with next(Path('results').glob('video_*/frames.csv')).open() as f:
                row = next(csv.DictReader(f))
            self.assertEqual((row['trigger'],row['saved']),('1',''))
            self.assertIn('保存失败',ui.call_args.args[-2])
            self.assertIsNone(ui.call_args.args[-3])

    def test_dual_pinch(self):
        a,b = [[(x,y)]*21 for x,y in [(0.2,0.2),(0.8,0.8)]]
        a[9]=b[9]=(.5,.5)
        self.assertEqual(gesture([a,b],640,480)[0], R)
        b[8]=(0.,0.)
        self.assertIsNone(gesture([a,b],640,480)[0])
        self.assertIsNone(gesture([a],640,480)[0])
        self.assertIsNone(gesture([],640,480)[0])
        b[8] = (.8,.8)
        self.assertEqual(gesture([b,a],640,480)[0], R)

    def test_pinch_scale_and_aspect(self):
        for scale in (.125,.25):
            pts = [(0.,0.)]*21
            pts[9] = (scale,0.)
            pts[8] = (0.,scale/2)
            self.assertAlmostEqual(pinch_ratio(pts,800,400), .25)
            self.assertAlmostEqual(pinch_ratio(pts,400,800), 1.)
        pts[9] = pts[0]
        self.assertTrue(np.isinf(pinch_ratio(pts,800,400)))

    def test_strict_pinch_threshold(self):
        a,b = [(0.,0.)]*21, [(.8,.8)]*21
        a[9] = (.5,0.)
        b[9] = (.4,.8)
        for x,accepted in [(.149,True),(.150,False),(.151,False)]:
            a[8] = (x,0.)
            self.assertEqual(gesture([a,b],200,100)[0] is not None,accepted)

    def locked(self):
        c = Controller()
        for i in range(8):
            d = c.update(i/10,2,R)
        self.assertEqual(d.state,'LOCKED')
        return c

    def test_sustained_false_negatives_can_trigger(self):
        # The hands could remain occluded. These are successful, empty observations.
        c = self.locked()
        self.assertFalse(process(c,.8,[],None).capture)
        for t in (1.,1.2,1.4,1.549):
            self.assertFalse(process(c,t,[],None).capture)
        self.assertTrue(process(c,1.55,[],None).capture)
        self.assertFalse(process(c,1.65,[],None).capture)

    def test_occlusion_reentry_then_cancel(self):
        c = self.locked()
        for i in range(8,15):
            self.assertFalse(c.update(i/10,0).capture)
        self.assertEqual(c.update(1.5,1).state,'LOCKED')
        for i in range(16,24):
            self.assertFalse(c.update(i/10,0).capture)
        d = c.update(2.4,0,cancel=True)
        self.assertEqual((d.state,d.capture),('IDLE',False))
        for i in range(25,36):
            self.assertFalse(c.update(i/10,0).capture)

    def test_missing_font_message(self):
        from viewfinder import font
        with patch('viewfinder.ImageFont.truetype',side_effect=OSError):
            with self.assertRaisesRegex(OSError,'微软雅黑'):
                font(37,True)
