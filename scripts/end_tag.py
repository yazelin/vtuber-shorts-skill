#!/usr/bin/env python3
"""在成片最後一小段疊上頻道帳號字卡，不配音、不加長片長。

用法：
  end_tag.py in.mp4 out.mp4 --handle @channel --text 訂閱看更多 --accent '#ff9fd0'

字卡預設放在 y=1530（render.py 的進度點線那一列）：在角色字幕下方、
場景條上方，Shorts 底部的標題與頻道列蓋不到。版面不同時用 --y 調。
只重編影像，聲音直接複製，片長不變，循環播放時接回開頭不會多出空白。
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_ZH = '/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
FONT_EN = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'csv=p=0', str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout)


def card(a, W=1080, H=1920):
    """透明底整幅 PNG：深色圓角膠囊＋重點色邊框，帳號用等寬英文字、說明用中文。"""
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    en = ImageFont.truetype(a.font_en, a.size)
    zh = ImageFont.truetype(a.font_zh, a.size, index=3)
    sep = '  ・  '
    w1, w2, w3 = en.getlength(a.handle), zh.getlength(sep), zh.getlength(a.text)
    w = w1 + w2 + w3
    padx, h = 44, int(a.size * 1.9)
    x0, y0 = (W - w) / 2 - padx, a.y - h / 2
    d.rounded_rectangle((x0, y0, x0 + w + 2 * padx, y0 + h), radius=h // 2,
                        fill=a.bg, outline=a.accent, width=4)
    x = (W - w) / 2
    d.text((x, a.y), a.handle, font=en, anchor='lm', fill=a.accent)
    d.text((x + w1, a.y), sep, font=zh, anchor='lm', fill='#8a93b8')
    d.text((x + w1 + w2, a.y), a.text, font=zh, anchor='lm', fill='white')
    return img


def main():
    p = argparse.ArgumentParser()
    p.add_argument('src')
    p.add_argument('out')
    p.add_argument('--handle', required=True)
    p.add_argument('--text', default='訂閱看更多')
    p.add_argument('--accent', default='#62ffdd')
    p.add_argument('--bg', default='#0b0f28')
    p.add_argument('--y', type=int, default=1530)
    p.add_argument('--size', type=int, default=38)
    p.add_argument('--hold', type=float, default=1.4, help='字卡停留秒數（從片尾往前算）')
    p.add_argument('--fade', type=float, default=0.2)
    p.add_argument('--drop-last', type=int, default=0, help='剪掉片尾幾格（例如底圖比影片短、最後一格變黑）')
    p.add_argument('--font-zh', default=FONT_ZH)
    p.add_argument('--font-en', default=FONT_EN)
    a = p.parse_args()

    total = duration(a.src) - a.drop_last / 30
    start = max(0.0, total - a.hold)
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / 'tag.png'
        card(a).save(png)
        cut = f"trim=end={total:.4f}," if a.drop_last else ''
        graph = (f"[0:v]{cut}setpts=PTS-STARTPTS[s];[1:v]format=rgba,fade=t=in:st={start:.3f}:d={a.fade}:alpha=1[t];"
                 f"[s][t]overlay=0:0:enable='gte(t,{start:.3f})':shortest=1[v]")
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.src, '-loop', '1', '-i', str(png),
                        '-filter_complex', graph, '-map', '[v]', '-map', '0:a?',
                        '-c:v', 'libx264', '-crf', '16', '-preset', 'slow', '-pix_fmt', 'yuv420p',
                        '-r', '30', *(['-af', f'atrim=end={total:.4f}', '-c:a', 'aac', '-b:a', '160k'] if a.drop_last else ['-c:a', 'copy']), '-movflags', '+faststart', a.out], check=True)
    print(f'{a.out}  片長 {total:.2f}s → {duration(a.out):.2f}s，字卡 {start:.2f}s 起')


if __name__ == '__main__':
    main()
