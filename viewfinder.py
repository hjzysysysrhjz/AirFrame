"""OpenCV BGR viewfinder. The input frame is read-only."""
from functools import lru_cache
from pathlib import Path
import os

import cv2 as cv
import numpy as np
from PIL import ImageFont, ImageDraw, Image

INK, PANEL, LINE = (26,19,14), (42,31,21), (68,54,37)
WHITE, MUTED, MINT, AMBER = (246,244,231), (185,164,138), (185,226,53), (77,188,255)
STATES = {
    'IDLE': ('等待双手', '两手拇指和食指分别捏合，选取对角'),
    'SELECTING': ('正在框选', '保持双手稳定，等待锁定'),
    'LOCKED': ('取景已锁定', '请将双手移出整个画面'),
    'CLEARING': ('未检出手', '若手仍在画面内，请按 C 取消拍摄'),
    'CAPTURED': ('触发快门', '请查看右侧保存结果'),
}
EDGES = [(0,1,2,3,4),(0,5,6,7,8),(5,9,10,11,12),(9,13,14,15,16),(13,17,18,19,20),(17,0)]


@lru_cache(24)
def font(size, bold):
    directory = Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    path = directory/('msyhbd.ttc' if bold else 'msyh.ttc')
    try:
        return ImageFont.truetype(str(path), size)
    except OSError as exc:
        raise OSError(f'无法加载字体 {path}，请安装或修复微软雅黑常规和粗体。') from exc


@lru_cache(240)
def label(s, size, bold):
    f = font(size,bold)
    im = Image.new('L',(int(f.getlength(s))+6,size*2))
    ImageDraw.Draw(im).text((1,0),s,font=f,fill=255,anchor='lt')
    return np.asarray(im)[:,:,None].astype('float32')/255


def text(im, s, x, y, size=16, color=WHITE, bold=False):
    a = label(s,size,bold)
    dest = im[y:y+a.shape[0], x:x+a.shape[1]]
    a = a[:dest.shape[0],:dest.shape[1]]
    dest[:] = dest*(1-a) + a*np.float32(color)


def fit(dest, img):
    h,w = dest.shape[:2]
    scale = min(w/img.shape[1], h/img.shape[0])
    a,b = max(1,round(img.shape[1]*scale)),max(1,round(img.shape[0]*scale))
    x,y = (w-a)//2,(h-b)//2
    dest[y:y+b,x:x+a] = cv.resize(img,(a,b))
    return dest[y:y+b,x:x+a]


def render(raw, hands, ratios, decision, fps, source, preview, notice, prompt):
    ui = np.full((680,1152,3),INK,np.uint8)
    ui[72:612,902:1132] = PANEL
    ui[72:612,20:884] = (10,8,6)
    img = fit(ui[72:612,20:884],raw)
    h,w = img.shape[:2]
    accent = AMBER if decision.state=='SELECTING' else MINT
    if decision.roi:
        x,y,r,b = np.rint(np.array(decision.roi)*[w-1,h-1,w-1,h-1]).astype(int)
        dim = cv.convertScaleAbs(img,alpha=.48)
        dim[y:b,x:r] = img[y:b,x:r]
        img[:] = dim
        grid = img.copy()
        for i in (1,2):
            xx,yy = x+(r-x)*i//3,y+(b-y)*i//3
            cv.line(grid,(xx,y),(xx,b),WHITE)
            cv.line(grid,(x,yy),(r,yy),WHITE)
        cv.addWeighted(grid,.45,img,.55,0,dst=img)
        cv.rectangle(img,(x,y),(r,b),accent,1)
        for xx,dx in [(x,1),(r,-1)]:
            for yy,dy in [(y,1),(b,-1)]:
                cv.line(img,(xx,yy),(xx+dx*23,yy),accent,4)
                cv.line(img,(xx,yy),(xx,yy+dy*23),accent,4)
    for hand,ratio in zip(hands,ratios):
        pts = np.int32(np.asarray(hand)*[w-1,h-1])
        cv.polylines(img,[pts[list(e)] for e in EDGES],False,WHITE,1,cv.LINE_AA)
        for p in pts:
            cv.circle(img,p,3,MINT,-1,cv.LINE_AA)
        if ratio<.30:
            cv.circle(img,(pts[4]+pts[8])//2,11,AMBER,3,cv.LINE_AA)
    for x,y,dx,dy in [(21,73,1,1),(882,73,-1,1),(882,610,-1,-1),(21,610,1,-1)]:
        cv.line(ui,(x,y),(x+dx*20,y),MINT,2)
        cv.line(ui,(x,y),(x,y+dy*20),MINT,2)
    cv.circle(ui,(42,35),16,MINT,2,cv.LINE_AA)
    cv.circle(ui,(42,35),7,MINT,-1,cv.LINE_AA)
    text(ui,'AirFrame',71,21,29,WHITE,True)
    text(ui,'手势取景',231,30,15,MUTED)
    text(ui,source,606,28,15,MINT,True)
    text(ui,f'{fps:4.1f} FPS',782,27,16,WHITE,True)
    text(ui,'C  取消     Q  退出',935,28,16,MUTED)
    title,hint = STATES[decision.state]
    text(ui,decision.state,922,94,14,accent,True)
    text(ui,title,921,124,26,WHITE,True)
    ui[174:178,922:1112]=LINE
    ui[174:178,922:922+int(190*decision.progress)]=accent
    text(ui,'手部检测',922,209,15,MUTED)
    text(ui,f'{len(hands)} / 2',1064,209,16,WHITE,True)
    for i in range(2):
        text(ui,f'捏合比  0{i+1}',922,248+36*i,15,MUTED)
        value = ratios[i] if i<len(ratios) else None
        text(ui,'—' if value is None else f'{value:.2f}',1063,248+36*i,16,
             MINT if value is not None and value<.30 else WHITE)
    ui[329,922:1112]=LINE
    text(ui,'最近保存',922,355,16,WHITE,True)
    ui[393:533,922:1112]=INK
    if preview is None:
        text(ui,'暂无照片',984,455,15,MUTED)
    else:
        fit(ui[393:533,922:1112],preview)
    text(ui,notice,921,557,14,AMBER if '失败' in notice else MINT)
    text(ui,hint,24,634,19,WHITE,True)
    text(ui,prompt or '双手取景    /    自动快门',500,634,18,MINT,True)
    return ui
