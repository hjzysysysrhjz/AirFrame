"""AirFrame — run from the project directory. No recording until Space in lab mode."""
import argparse
import csv
import hashlib
import sys
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from time import perf_counter, sleep

import cv2 as cv
import mediapipe as mp
import numpy as np

from airframe_core import Controller, Decision, pinch_ratio, rectangle, valid_roi
from viewfinder import render

MODEL = Path(__file__).resolve().parent / 'models/hand_landmarker.task'
SHA = 'fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1'
STEPS = [
    (4, 'prepare', '准备，保持正常光照'),
    (14, 'normal', '一手左上一手右下捏合，锁定后移出'),
    (24, 'hold', '双手框选后稳住 3 秒，再移出'),
    (32, 'brief', '快速捏合即松开，不要保持，重复两次'),
    (42, 'far', '双手远离镜头，框选锁定后移出'),
    (52, 'dim', '降低灯光，框选锁定后移出'),
    (60, 'restore', '恢复灯光，再拍一次'),
]


def detector():
    data = MODEL.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError('模型 SHA-256 不匹配，请重新下载原版模型')
    base = mp.tasks.BaseOptions
    vision = mp.tasks.vision
    return vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=base(model_asset_buffer=data, delegate=base.Delegate.CPU),
        running_mode=vision.RunningMode.VIDEO, num_hands=2))


def gesture(hands, w, h):
    ratios = [pinch_ratio(hand,w,h) for hand in hands]
    roi = None
    if len(hands)==2 and max(ratios)<.30:
        centers = [tuple((a+b)/2 for a,b in zip(hand[4],hand[8])) for hand in hands]
        roi = rectangle(*centers)
    return roi, ratios


def process(controller, t, hands, roi, cancel=False):
    if hands is None:
        controller.reset()
        return Decision('IDLE',None)
    return controller.update(t, len(hands), roi, cancel)


def crop(raw, roi):
    h,w = raw.shape[:2]
    x,y,r,b = np.rint(np.asarray(roi)*[w,h,w,h]).astype(int)
    if not valid_roi(roi) or x>=r or y>=b:
        raise ValueError('裁剪区域无效')
    return raw[y:b,x:r].copy()


def save(path, img):
    path = Path(path)
    ok, buf = cv.imencode(path.suffix,img)
    if not ok or path.write_bytes(buf.tobytes()) != buf.nbytes:
        raise OSError('图片写入失败')


def frame_log(stack, folder):
    folder.mkdir(parents=True)
    log = csv.writer(stack.enter_context((folder/'frames.csv').open('x', newline='', encoding='utf8')))
    log.writerow('t,stage,hands,r1,r2,x,y,right,bottom,fx,fy,fr,fb,state,progress,trigger,saved,infer_ms,luma,frame,ms,cancel'.split(','))
    return log


def run(args):
    live = args.video is None
    steps = STEPS
    if args.light:
        args.lab = True
        steps = [(15,'side','手机侧光，双手框选，锁定后移出')]
    duration = steps[-1][0]
    if args.lab and not live:
        raise ValueError('实验录制仅用于摄像头；回放请单独指定 --video')
    with ExitStack() as stack:
        cap = cv.VideoCapture(args.camera,cv.CAP_DSHOW) if live else cv.VideoCapture(args.video)
        if live and not cap.isOpened():
            cap.release()
            cap = cv.VideoCapture(args.camera)
        stack.callback(cap.release)
        if not cap.isOpened():
            raise RuntimeError('摄像头无法打开，请检查隐私权限、占用或 --camera 编号。可用 --video 文件路径回放。'
                               if live else '视频无法打开，请检查路径和编码')
        if live:
            cap.set(cv.CAP_PROP_FRAME_WIDTH,640)
            cap.set(cv.CAP_PROP_FRAME_HEIGHT,480)
        rate = cap.get(cv.CAP_PROP_FPS)
        if not live and not (0 < rate <= 1000):
            raise ValueError('视频帧率无效')
        model = stack.enter_context(detector())
        stack.callback(cv.destroyAllWindows)
        c = Controller()
        prev = -1
        n = 0
        fps = 0.
        preview = None
        notice = '等待首次拍摄'
        start = last = perf_counter()
        recording = False
        key = -1
        seen = set()
        folder = Path('photos')
        if not live:
            folder = Path('results')/datetime.now().strftime('video_%Y%m%d_%H%M%S_%f')
            log = frame_log(stack, folder)
            print('Replay',args.video,rate,'FPS ->',folder,flush=True)
        while True:
            ok, raw = cap.read()
            now = perf_counter()
            if not ok or raw is None:
                c.reset()
                if live or n==0:
                    raise RuntimeError('读取画面失败，已取消拍摄。请检查设备或改用 --video。')
                print('视频结束或读取中断，已停止处理。')
                break
            if live:
                raw = cv.flip(raw,1)
            h,w = raw.shape[:2]
            if key==32 and args.lab and not recording:
                folder = Path('results')/datetime.now().strftime('lab_%Y%m%d_%H%M%S')
                log = frame_log(stack, folder)
                writers = []
                for name,size in [('raw',(w,h)),('demo',(1152,680))]:
                    writer = cv.VideoWriter(str(folder/(name+'.mp4')),cv.VideoWriter_fourcc(*'mp4v'),15,size)
                    stack.callback(writer.release)
                    if not writer.isOpened():
                        raise OSError('无法创建录像')
                    writers.append(writer)
                rec_start = perf_counter()
                recording = True
                count = 0
                c.reset()
                print('Recording', folder, flush=True)
            elapsed = max(0,now-rec_start) if recording else 0
            if elapsed>=duration:
                print('Completed',folder,elapsed,flush=True)
                (folder/'duration.txt').write_text(str(elapsed))
                break
            ms = max(prev+1, round(1000*((now-start) if live else n/rate)))
            prev = ms
            tic = perf_counter()
            try:
                rgb = mp.Image(image_format=mp.ImageFormat.SRGB,data=cv.cvtColor(raw,cv.COLOR_BGR2RGB))
                result = model.detect_for_video(rgb,ms)
                hands = [[(p.x,p.y) for p in hand] for hand in result.hand_landmarks]
            except Exception as exc:
                process(c,ms/1000,None,None)
                raise RuntimeError('推理失败，已取消拍摄：'+str(exc)) from exc
            cost = (perf_counter()-tic)*1000
            roi, ratios = gesture(hands,w,h)
            standby = args.lab and not recording
            d = process(c,ms/1000,hands,roi,standby or key in (67,99))
            saved = ''
            if d.capture:
                try:
                    photo = crop(raw,d.roi)
                    folder.mkdir(exist_ok=True)
                    path = folder/datetime.now().strftime('shot_%H%M%S_%f.png')
                    save(path,photo)
                    saved = path.name
                    preview = photo
                    notice = f'已保存   {photo.shape[1]} × {photo.shape[0]}'
                    print(path,flush=True)
                except (ValueError, OSError, cv.error) as exc:
                    notice = '本次保存失败，请检查目录'
                    print(notice,exc,file=sys.stderr)
            if n and now>last:
                fps = (.88*fps+.12/(now-last)) if fps else 1/(now-last)
            last = now
            prompt = f'按空格开始 {duration} 秒录制' if standby else ''
            if recording:
                end,stage,action = next(s for s in steps if s[0]>elapsed)
                prompt = f'REC  {int(elapsed):02d}s   {action}  {int(end-elapsed)+1}s'
            ui = render(raw,hands,ratios,d,fps,'CAM   /   LIVE' if live else 'VIDEO   /   PLAY',preview,notice,prompt)
            if recording or not live:
                if not live:
                    elapsed,stage = n/rate,'video'
                log.writerow([round(elapsed,5),stage,len(hands),*(ratios+['']*(2-len(ratios))),
                              *(roi or ['']*4),*(d.roi or ['']*4),d.state,round(d.progress,4),
                              int(d.capture),saved,round(cost,3),round(cv.mean(cv.cvtColor(raw,cv.COLOR_BGR2GRAY))[0],2),
                              n,ms,int(key in (67,99))])
            if recording:
                while count<=int(elapsed*15):
                    writers[0].write(raw)
                    writers[1].write(ui)
                    count+=1
                if d.state not in seen or saved:
                    save(folder/(saved.replace('shot','ui') if saved else d.state+'.png'),ui)
                    seen.add(d.state)
            cv.imshow('AirFrame',ui)
            n+=1
            if not live:
                sleep(max(0,start+n/rate-perf_counter()-.002))
            key = cv.waitKey(1)&255
            if key in (27,81,113) or cv.getWindowProperty('AirFrame',cv.WND_PROP_VISIBLE)<1:
                break


if __name__=='__main__':
    parser = argparse.ArgumentParser(description='AirFrame 手势取景')
    parser.add_argument('--video',help='本地视频路径')
    parser.add_argument('--camera',type=int,default=0)
    parser.add_argument('--light',action='store_true',help='侧光补拍 15 秒')
    parser.add_argument('--lab',action='store_true',help='按空格开始 60 秒引导实拍')
    try:
        run(parser.parse_args())
    except (ValueError,OSError,RuntimeError,cv.error) as exc:
        sys.exit(f'AirFrame | {exc}')
