# 达芬奇搭《北纬30°》MV 分层工程（4K 30p，一层一轨）。不能在终端里直接 python 跑：里面的 resolve 是达芬奇给的。
# 打开达芬奇，在「工作区 → 控制台」里选 Py3，先设 import os; os.environ['DLX_MV_OUT'] = '<out 目录的绝对路径>'，
# 再 exec(open('<这个文件的绝对路径>').read())，最后 print(result) 看结果。用 DaVinci MCP 的话要用 run_script_unsafe（run_script 的沙盒里没有 os）。
# 先存好用户当前打开的工程，再新建工程（每个交付物一个新工程）。
# AppendToTimeline 的 endFrame 不含在内（填 b 放上 b 帧）。播放帧率脚本设不上（停在 24）：
# 建完后导出 drp，把里面的播放帧率改成 30，再导入成正式工程名。
# V1 画面底层（天空、氛围、插画、地形线、卫星条带、成环地球）；V2 地名（带透明）；V3 HUD 与文字（开头字幕、读数、
# 进度环、乐器面板、大数字、片尾，带透明）；V4 成片参考（默认关）。三层叠起来 = 成片。辉光、颗粒、调色都在达芬奇里做。
# A1 混音（出片用）；A2 开头 AI 配音、A3 音乐分轨，默认关（两条相加 = 混音）。
import os
B = os.environ.get('DLX_MV_OUT', os.path.abspath('mv/out'))  # Remotion 的 out 目录（里面有 layers/）
NAME = 'MV_北纬30度_分层_4K_30p_v1'
TL_NAME = '北纬30_MV_分层_v1'
TOTAL = 7854
VID = (('layers/V1_画面底层_4K.mp4', '画面底层（天空 · 插画 · 地形 · 条带）'),
       ('layers/V2_地名_4K_alpha.mov', '地名（带透明）'),
       ('layers/V3_HUD与文字_4K_alpha.mov', 'HUD 与文字（带透明）'),
       ('full/北纬30_MV_4K_v4.mp4', '参考：成片 v4（默认关）'))
AUD = (('layers/A1_混音.wav', '混音（出片用）'), ('layers/A2_开头配音.wav', '开头 AI 配音分轨'), ('layers/A3_音乐.wav', '音乐分轨'))

pm = resolve.GetProjectManager()
cur = pm.GetCurrentProject()
prev = cur.GetName() if cur else None
if cur:
    pm.SaveProject()
proj = pm.CreateProject(NAME) or pm.LoadProject(NAME)
for k, v in (('timelineResolutionWidth', '3840'), ('timelineResolutionHeight', '2160'), ('timelineFrameRate', '30'), ('timelinePlaybackFrameRate', '30')):
    proj.SetSetting(k, v)
mp = proj.GetMediaPool()
paths = [B + '/' + p for p, _ in VID + AUD]
items = mp.ImportMedia(paths) or []
clips = {it.GetClipProperty('File Path').split('/')[-1]: it for it in items}
tl = mp.CreateEmptyTimeline(TL_NAME)
proj.SetCurrentTimeline(tl)
s = tl.GetStartFrame()
while tl.GetTrackCount('video') < len(VID):
    tl.AddTrack('video')
while tl.GetTrackCount('audio') < len(AUD):
    tl.AddTrack('audio', 'stereo')
infos = []
for i, (p, n) in enumerate(VID):
    tl.SetTrackName('video', i + 1, n)
    infos.append({'mediaPoolItem': clips[p.split('/')[-1]], 'startFrame': 0, 'endFrame': TOTAL, 'mediaType': 1, 'trackIndex': i + 1, 'recordFrame': s})
for i, (p, n) in enumerate(AUD):
    tl.SetTrackName('audio', i + 1, n)
    infos.append({'mediaPoolItem': clips[p.split('/')[-1]], 'startFrame': 0, 'endFrame': TOTAL, 'mediaType': 2, 'trackIndex': i + 1, 'recordFrame': s})
added = mp.AppendToTimeline(infos) or []
tl.SetTrackEnable('video', len(VID), False)
for i in range(2, len(AUD) + 1):
    tl.SetTrackEnable('audio', i, False)
res = []
for tt, n in (('video', len(VID)), ('audio', len(AUD))):
    for i in range(1, n + 1):
        for it in tl.GetItemListInTrack(tt, i) or []:
            res.append([tt, i, it.GetName(), it.GetStart() - s, it.GetEnd() - s, it.GetDuration()])
pm.SaveProject()
result = {'prev': prev, 'proj': proj.GetName(), 'tl': tl.GetName(), 'start': s, 'imported': len(items), 'added': len(added), 'want': len(infos), 'items': res,
          'playback': proj.GetSetting('timelinePlaybackFrameRate')}
