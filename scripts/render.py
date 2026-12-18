#!/usr/bin/env python3
"""把直播片段合成 1080x1920 直式精華短片。

用法: python3 render.py cuts.json [片段 id ...]
不給 id 就全部合成。輸出在 cuts.json 的 out 資料夾：<id>.mp4、<id>.png(封面)、<id>.jpg(縮圖)。
片段規格見 examples/cuts.example.json 與 SKILL.md。
"""
import json, os, subprocess as sp, sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920


def load(path):
    spec = json.load(open(path, encoding='utf-8'))
    base = os.path.dirname(os.path.abspath(path))
    spec.setdefault('font_zh', '/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc')
    spec.setdefault('font_zh_index', 3)
    spec.setdefault('font_en', '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf')
    spec.setdefault('header', 'LIVE CUT')
    spec.setdefault('name_label', 'AI VTuber')
    spec.setdefault('face_crop', '320:200:958:462')
    spec.setdefault('scene_crop', '938:370:26:85')
    spec['out'] = os.path.join(base, spec.get('out', 'out'))
    for c in spec['cuts']:
        c['source'] = os.path.join(base, c['source'])
    return spec


def font(spec, size, en=False):
    if en:
        return ImageFont.truetype(spec['font_en'], size)
    return ImageFont.truetype(spec['font_zh'], size, index=spec['font_zh_index'])


def text(d, spec, xy, s, size, color, en=False):
    d.text(xy, s, font=font(spec, size, en), anchor='mm', fill=color)


def fit(spec, s, size, width):
    """字太長就縮到放得下，不換行。"""
    while size > 30 and font(spec, size).getlength(s) > width:
        size -= 2
    return size


def matte(spec, cut):
    """不會動的底圖：點陣底、標題、問題泡泡、立繪框、名牌、進度條、下方場景區漸層。"""
    c = cut.get('accent', '#62ffdd')
    im = Image.new('RGBA', (W, H), '#0d1027')
    d = ImageDraw.Draw(im)
    for y in range(0, H, 54):
        for x in range(0, W, 54):
            d.rectangle((x, y, x + 3, y + 3), fill='#383658')
    for x in (73, 937):
        d.line((x, 110, x + 54, 110), fill=c, width=4)
    text(d, spec, (511, 112), f"{spec['header']}     {cut['id']}", 32, c, en=True)
    text(d, spec, (511, 246), cut['title'], fit(spec, cut['title'], 87, 940), 'white')
    d.rounded_rectangle((69, 371, 963, 512), 34, fill='#232943', outline='#5a6080', width=3)
    d.polygon([(132, 504), (132, 536), (177, 504)], fill='#232943')
    text(d, spec, (569, 435), cut['question'], fit(spec, cut['question'], 62, 760), '#f9f9ff')
    text(d, spec, (145, 435), 'Q', 58, c, en=True)
    d.rounded_rectangle((39, 582, 1040, 1210), 28, fill=(0, 0, 0, 0), outline=c, width=4)
    for x in (78, 930):
        d.rectangle((x, 578, x + 61, 587), fill=c)
    text(d, spec, (511, 1277), spec['name_label'], 36, c)
    for x in range(75, 958, 16):
        d.rectangle((x, 1525, x + 6, 1530), fill=c if x < 188 else '#574e75')
    d.rectangle((0, 1580, W - 1, H), fill=(0, 0, 0, 0))
    for j in range(230):
        d.line((0, 1580 + j, W, 1580 + j), fill=(13, 16, 39, 255 - j))
    return im


def frames(spec, cut, folder):
    """每一句字幕一張整頁 PNG；第一張是開頭停留時的引言(誰留言、幾分鐘後)。最後一句用重點色。"""
    c = cut.get('accent', '#62ffdd')
    base = matte(spec, cut)
    lines = [(cut.get('lead_label', ''), None)] + [tuple(p) for p in cut['phrases']]
    paths = []
    for j, (s, _) in enumerate(lines):
        a = base.copy()
        if s:
            text(ImageDraw.Draw(a), spec, (511, 1394), s, min(95, 869 // max(1, len(s))),
                 c if j == len(lines) - 1 else '#fdfaff')
        p = os.path.join(folder, f'{j}.png')
        a.save(p)
        paths.append(p)
    return paths


def render(spec, cut):
    lead = float(cut.get('lead', 1.2))
    t, e = float(cut['answer_start']), float(cut['answer_end'])
    end = round(e - t + lead, 3)
    out = spec['out']
    work = os.path.join(out, '.work', cut['id'])
    os.makedirs(work, exist_ok=True)
    pngs = frames(spec, cut, work)
    face = cut.get('face_crop', spec['face_crop'])
    scene = cut.get('scene_crop', spec['scene_crop'])
    v = (f'[0:v]split[face][scene];[face]crop={face},scale=1004:632:flags=lanczos,setsar=1,'
         f'pad={W}:{H}:38:580[can];[scene]crop={scene},scale={W}:-2:flags=lanczos,setsar=1,'
         f'eq=brightness=-0.09[sc];[can][sc]overlay=0:1580[k0];')
    args = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-ss', str(max(0, t - lead)),
            '-t', str(end), '-i', cut['source']]
    cuts = [0] + [round(float(o) + lead, 3) for _, o in cut['phrases']] + [end]
    for j in range(len(cuts) - 1):
        args += ['-i', pngs[j]]
        v += f"[k{j}][{j + 1}:v]overlay=0:0:enable='between(t,{cuts[j]},{cuts[j + 1]})'[k{j + 1}];"
    v += f'[k{len(cuts) - 1}]format=yuv420p[v];'
    # 開頭停留時只放畫面不放聲音，答案開口那一刻才進聲音，避免上一句尾巴漏進來
    v += (f'[0:a]atrim=start={lead}:end={end},asetpts=PTS-STARTPTS,afade=t=in:d=0.045,'
          f'adelay={round(lead * 1000)}:all=1,afade=t=out:st={end - .32}:d=0.30[vox];')
    if cut.get('chime', True):
        v += ('sine=f=784:d=0.17,afade=t=out:d=0.17,adelay=65[ping];'
              'sine=f=1175:d=0.25,afade=t=out:d=0.24,adelay=176[pong];'
              '[vox][ping][pong]amix=inputs=3:normalize=0,alimiter=limit=0.85:level=0:latency=1[a]')
    else:
        v += '[vox]alimiter=limit=0.85:level=0:latency=1[a]'
    mp4 = os.path.join(out, cut['id'] + '.mp4')
    sp.run(args + ['-filter_complex', v, '-map', '[v]', '-map', '[a]', '-c:v', 'libx264',
                   '-preset', 'veryfast', '-crf', '16', '-r', '30', '-c:a', 'aac', '-b:a', '192k',
                   '-ar', '48000', '-movflags', '+faststart', '-t', str(end), mp4], check=True)
    png = os.path.join(out, cut['id'] + '.png')
    sp.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', str(max(0, end - 1.0)), '-i', mp4,
            '-frames:v', '1', png], check=True)
    Image.open(png).resize((270, 480)).convert('RGB').save(os.path.join(out, cut['id'] + '.jpg'))
    print(mp4, end, 's')


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    spec = load(sys.argv[1])
    want = set(sys.argv[2:])
    os.makedirs(spec['out'], exist_ok=True)
    for cut in spec['cuts']:
        if not want or cut['id'] in want:
            render(spec, cut)


if __name__ == '__main__':
    main()
