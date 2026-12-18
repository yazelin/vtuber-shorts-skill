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
    if not cut.get('motion', spec.get('motion')):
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


# ---- 動態字幕：時間與曲線取自 Motion Library(motion.kittenjam.com)
# 標題 77 亂碼揭示、一般字幕 76 逐字升起、最後一句 41 文字爆開
FPS = 30
SCRAMBLE = '甲乙丙丁戊己庚辛#%&01XZ'


def bezier(x1, y1, x2, y2):
    """CSS cubic-bezier 的緩動函式。"""
    def f(t):
        lo, hi = 0.0, 1.0
        for _ in range(40):
            u = (lo + hi) / 2
            x = 3 * x1 * u * (1 - u) ** 2 + 3 * x2 * u * u * (1 - u) + u ** 3
            lo, hi = (u, hi) if x < t else (lo, u)
        return 3 * y1 * u * (1 - u) ** 2 + 3 * y2 * u * u * (1 - u) + u ** 3
    return f


BURST_EASE = bezier(.2, 1.6, .4, 1)


def power4_out(p):
    return 1 - (1 - min(1, max(0, p))) ** 4


def slots(spec, s, size):
    """每個字的左緣 x(以整句置中)，動畫時字不會左右跳。"""
    f = font(spec, size)
    w = f.getlength(s)
    return [511 - w / 2 + f.getlength(s[:i]) for i in range(len(s))], w


def draw_title(spec, cut, d, t, rng):
    s = cut['title']
    size = fit(spec, s, 87, 940)
    f = font(spec, size)
    xs, _ = slots(spec, s, size)
    dur, hold = 0.85, 0.25          # 原效果 1.8 秒、revealDelay 0.4，縮到開頭停留時間內
    shown = len(s) if t >= dur else max(0, int((t - hold) / (dur - hold) * len(s))) if t > hold else 0
    c = cut.get('accent', '#62ffdd')
    for i, ch in enumerate(s):
        if i < shown or ch.strip() == '':
            d.text((xs[i], 246), ch, font=f, anchor='lm', fill='white')
        else:
            d.text((xs[i], 246), rng.choice(SCRAMBLE), font=f, anchor='lm', fill=c)


def rise_line(spec, base, s, size, color, t):
    """76 逐字升起：每字從遮罩下方 110% 滑上來，0.8 秒 power4.out，間隔 0.06 秒(字多時壓縮到 0.45 秒內)。"""
    f = font(spec, size)
    xs, w = slots(spec, s, size)
    top, bottom = 1394 - size * 0.72, 1394 + size * 0.72
    band = Image.new('RGBA', (W, int(bottom - top)), (0, 0, 0, 0))
    d = ImageDraw.Draw(band)
    gap = min(0.06, 0.45 / max(1, len(s)))
    for i, ch in enumerate(s):
        p = power4_out((t - i * gap) / 0.8)
        if p <= 0:
            continue
        y = (1394 - top) + (1 - p) * size * 1.1
        d.text((xs[i], y), ch, font=f, anchor='lm', fill=color)
    base.alpha_composite(band, (0, int(top)))


def burst_line(spec, base, s, size, color, t):
    """41 文字爆開：0→1.25 倍(前 25%)→1 倍(35%)，1.8 秒一輪取前段；同時放射 14 條短線往外飛散。"""
    total = 1.8
    p = t / total
    if p < .25:
        k = BURST_EASE(p / .25) * 1.25
        a = min(1, p / .10)  # 原效果透明度跟著放大慢慢變實，影片上會發灰，改成前段就實心
    elif p < .35:
        k = 1.25 - BURST_EASE((p - .25) / .10) * .25
        a = 1
    else:
        k, a = 1, 1
    f = font(spec, size)
    w = f.getlength(s)
    pad = 40
    layer = Image.new('RGBA', (int(w + pad * 2), int(size * 1.6)), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((layer.width / 2, layer.height / 2), s, font=f, anchor='mm', fill=color)
    k = min(k, (W - 40) / layer.width)  # 曲線會衝過 1.25 倍，限制在畫面寬度內
    if k > 0.01:
        lw, lh = max(1, int(layer.width * k)), max(1, int(layer.height * k))
        img = layer.resize((lw, lh), Image.LANCZOS)
        if a < 1:
            img.putalpha(img.getchannel('A').point(lambda v: int(v * a)))
        base.alpha_composite(img, (int(511 - lw / 2), int(1394 - lh / 2)))
    # 放射線：12%～24% 從內圈出現並伸長，24%～45% 往外飛並消失
    import math
    d = ImageDraw.Draw(base)
    rx, ry = w * max(k, 1) / 2 + 24, size * 0.72
    for i in range(14):
        ang = math.radians(i * 360 / 14)
        if abs(math.sin(ang)) > .75:  # 正上正下那幾條會碰到名牌與進度條，不畫
            continue
        if .12 <= p < .24:
            q = (p - .12) / .12; r0, op, sy = 0 + q * 50, q, .2 + .8 * q
        elif .24 <= p < .45:
            q = (p - .24) / .21; r0, op, sy = 50 + q * 60, 1 - q, 1 - .7 * q
        else:
            continue
        L = 60 * sy
        cx, cy = 511 + math.cos(ang) * (rx + r0), 1394 + math.sin(ang) * (ry + r0 * .45)  # 上下壓扁，不碰名牌
        ex, ey = cx + math.cos(ang) * L, cy + math.sin(ang) * L * .45
        rgb = tuple(int(color[j:j + 2], 16) for j in (1, 3, 5))
        d.line((cx, cy, ex, ey), fill=rgb + (int(255 * op),), width=8)


def motion_frames(spec, cut, folder, lead, end):
    """逐格畫標題與字幕的透明圖層，給 ffmpeg 當影像序列疊上去。"""
    import random
    c = cut.get('accent', '#62ffdd')
    lines = [(cut.get('lead_label', ''), -lead)] + [(p[0], float(p[1])) for p in cut['phrases']]
    starts = [o + lead for _, o in lines]
    os.makedirs(folder, exist_ok=True)
    n = int(round(end * FPS))
    for k in range(n):
        t = k / FPS
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        draw_title(spec, cut, ImageDraw.Draw(im), t, random.Random(f"{cut['id']}-{k // 2}"))  # 亂碼每兩格換一次
        j = max(i for i, st in enumerate(starts) if st <= t + 1e-6)
        s, st = lines[j][0], starts[j]
        if s:
            size = min(95, 869 // max(1, len(s)))
            if j == len(lines) - 1:
                burst_line(spec, im, s, size, c, t - st)
            else:
                rise_line(spec, im, s, size, '#fdfaff', t - st)
        im.save(os.path.join(folder, f'{k:04d}.png'), compress_level=1)
    return os.path.join(folder, '%04d.png')


def render(spec, cut):
    lead = float(cut.get('lead', 1.2))
    t, e = float(cut['answer_start']), float(cut['answer_end'])
    end = round(e - t + lead, 3)
    out = spec['out']
    work = os.path.join(out, '.work', cut['id'])
    os.makedirs(work, exist_ok=True)
    motion = cut.get('motion', spec.get('motion'))
    pngs = [] if motion else frames(spec, cut, work)
    face = cut.get('face_crop', spec['face_crop'])
    scene = cut.get('scene_crop', spec['scene_crop'])
    v = (f'[0:v]split[face][scene];[face]crop={face},scale=1004:632:flags=lanczos,setsar=1,'
         f'pad={W}:{H}:38:580[can];[scene]crop={scene},scale={W}:-2:flags=lanczos,setsar=1,'
         f'eq=brightness=-0.09[sc];[can][sc]overlay=0:1580[k0];')
    args = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-ss', str(max(0, t - lead)),
            '-t', str(end), '-i', cut['source']]
    if motion:
        # 不動的底圖(點陣、問題泡泡、框)一張，動的標題與字幕一串逐格圖
        base_png = os.path.join(work, 'matte.png')
        matte(spec, cut).save(base_png)
        seq = motion_frames(spec, cut, os.path.join(work, 'm'), lead, end)
        args += ['-loop', '1', '-framerate', str(FPS), '-i', base_png, '-framerate', str(FPS), '-i', seq]
        v += "[k0][1:v]overlay=0:0:shortest=1[k1];[k1][2:v]overlay=0:0:eof_action=repeat[k2];[k2]format=yuv420p[v];"
    else:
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
