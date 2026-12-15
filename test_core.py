import unittest
from airframe_core import Controller, rectangle, pinch_ratio, valid_roi
R=(.2,.2,.8,.8)

class TestController(unittest.TestCase):
    def setUp(self): self.c=Controller()
    def lock(self):
        for i in range(8): d=self.c.update(i/10,2,R)
        self.assertEqual(d.state,'LOCKED')
    def test_capture_once(self):
        self.lock(); out=[self.c.update(i/10,0) for i in range(8,23)]
        self.assertEqual(sum(d.capture for d in out),1)
        self.assertEqual(next(d.roi for d in out if d.capture),R)
    def test_short_pinch(self):
        for i in range(4): self.c.update(i/10,2,R)
        self.assertEqual(self.c.update(.4,0).state,'IDLE')
    def test_drift_resets_hold(self):
        for i in range(8): d=self.c.update(i/10,2,(.2+i*.02,.2,.8,.8))
        self.assertEqual(d.state,'SELECTING')
    def test_hand_reappearance_restarts_clear(self):
        self.lock()
        for i in range(8,13): self.c.update(i/10,0)
        self.assertEqual(self.c.update(1.3,1).state,'LOCKED')
        for i in range(14,20): self.assertFalse(self.c.update(i/10,0).capture)
    def test_timeout(self):
        self.lock()
        for i in range(8,59): d=self.c.update(i/10,1)
        self.assertEqual(d.state,'IDLE')
    def test_frame_gap(self):
        self.lock(); self.assertEqual(self.c.update(1.2,0).state,'IDLE')
    def test_cancel(self):
        self.lock(); self.assertEqual(self.c.update(.8,0,cancel=True).state,'IDLE')
    def test_geometry(self):
        self.assertEqual(rectangle((.8,.2),(.2,.8)),R)
        self.assertFalse(valid_roi((.1,.2,.11,.8)))
        pts=[(0.,0.)]*21; pts[9]=(.1,0.); pts[4]=(.05,0.); pts[8]=(.06,0.)
        self.assertAlmostEqual(pinch_ratio(pts,640,480),.1)
    def test_timestamp(self):
        self.c.update(0,0)
        with self.assertRaises(ValueError): self.c.update(0,0)

if __name__=='__main__': unittest.main()
