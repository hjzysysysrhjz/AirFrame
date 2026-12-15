"""Dependency-free gesture-to-capture controller. Coordinates are normalized [0, 1]."""
from dataclasses import dataclass
from math import hypot, isfinite


def pinch_ratio(points, width, height):
    """Use pixel-space distances, normalized by wrist-to-middle-MCP length."""
    def d(i,j):
        return hypot((points[i][0]-points[j][0])*width,
                     (points[i][1]-points[j][1])*height)
    scale=d(0,9)
    return d(4,8)/scale if scale > 1e-6 else float('inf')


def rectangle(a,b):
    x1,x2=sorted((a[0],b[0])); y1,y2=sorted((a[1],b[1]))
    return tuple(max(0.,min(1.,v)) for v in (x1,y1,x2,y2))


def valid_roi(r):
    return r is not None and all(isfinite(v) for v in r) and 0 <= r[0] < r[2] <= 1 and 0 <= r[1] < r[3] <= 1 and r[2]-r[0]>=.12 and r[3]-r[1]>=.12


@dataclass(frozen=True)
class Decision:
    state: str
    roi: tuple | None
    capture: bool = False
    progress: float = 0.


class Controller:
    """Feed one observation per processed frame. candidate=None unless both pinch.
    hands is number of detected hands, not proof of physical absence.
    t is monotonic seconds. A capture event is emitted once per accepted selection.
    """
    def __init__(self, hold=.60, clear=.75, tolerance=.025, timeout=5., max_gap=.25):
        self.hold,self.clear,self.tolerance,self.timeout,self.max_gap=hold,clear,tolerance,timeout,max_gap
        self.last=None
        self.reset()

    def reset(self):
        self.state='IDLE'; self.anchor=None; self.roi=None
        self.since=None; self.lock_at=None; self.clear_at=None

    def update(self,t,hands,candidate=None,cancel=False):
        if not isfinite(t) or (self.last is not None and t<=self.last):
            raise ValueError('Timestamps must strictly increase')
        gap=self.last is not None and t-self.last>self.max_gap
        self.last=t
        if cancel or gap:
            self.reset()
            return Decision(self.state,None)
        if self.state=='CAPTURED':
            self.reset()
            return Decision('IDLE',None)
        if self.state in ('LOCKED','CLEARING'):
            if t-self.lock_at>=self.timeout:
                self.reset(); return Decision('IDLE',None)
            if hands != 0:
                self.clear_at=None; self.state='LOCKED'
                return Decision(self.state,self.roi)
            if self.clear_at is None: self.clear_at=t
            self.state='CLEARING'
            p=(t-self.clear_at)/self.clear
            if p>=1:
                self.state='CAPTURED'
                return Decision(self.state,self.roi,True,1.)
            return Decision(self.state,self.roi,False,p)
        if hands!=2 or not valid_roi(candidate):
            self.reset(); return Decision('IDLE',None)
        r=tuple(candidate)
        if self.anchor is None or max(abs(a-b) for a,b in zip(r,self.anchor))>self.tolerance:
            self.anchor=r; self.roi=r; self.since=t
        else:
            self.roi=tuple(.65*a+.35*b for a,b in zip(self.roi,r))
        self.state='SELECTING'
        p=(t-self.since)/self.hold
        if p>=1:
            self.state='LOCKED'; self.lock_at=t
        return Decision(self.state,self.roi,False,min(p,1.))
