#!/usr/bin/env python3
"""只下載直播回放的幾段，不抓整部。

用法: python3 fetch_dash.py <影片網址或 info.json> <秒數> [秒數 ...] [--before 15] [--after 24] [--video 136] [--audio 140] [--out .]
每個秒數產出 <秒數>.mp4，從 秒數-before 開始、長 before+after 秒。
做法：yt-dlp -J 拿到 DASH 分段清單(回放剛結束時 YouTube 給的是一秒一段)，平行下載需要的分段，
第一段保留初始化資料、後面每段從 moof 開始接，最後用 ffmpeg 原封不動把影音合成一檔。
回放處理完就沒有分段清單，自動改用 yt-dlp --download-sections(較慢、會重新壓縮切點)。
分段網址幾小時就過期；過期就重跑，不要沿用舊的 info.json。
"""
import argparse, concurrent.futures as cf, json, os, subprocess as sp, sys, urllib.request


def info(src):
    if os.path.exists(src):
        return json.load(open(src))
    return json.loads(sp.run(['yt-dlp', '-J', src], check=True, capture_output=True, text=True).stdout)


def frag_index(frags):
    """回傳每段的開始秒數；沒有 duration 欄位就當一秒一段。"""
    t, out = 0.0, []
    for f in frags:
        out.append(t)
        t += float(f.get('duration') or 1)
    return out


def get(url, path):
    if os.path.exists(path):
        return
    for _ in range(3):
        try:
            with urllib.request.urlopen(url, timeout=8) as r:
                b = r.read()
            if len(b) > 500:
                open(path, 'wb').write(b)
                return
        except Exception:
            pass
    raise RuntimeError('下載失敗 ' + path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('at', nargs='+', type=float)
    ap.add_argument('--before', type=float, default=15)
    ap.add_argument('--after', type=float, default=24)
    ap.add_argument('--video', default='136')
    ap.add_argument('--audio', default='140')
    ap.add_argument('--out', default='.')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    meta = info(a.src)
    fm = {f['format_id']: f for f in meta['formats']}
    if any(k not in fm or not fm[k].get('fragments') for k in (a.video, a.audio)):
        # 回放處理完(通常一兩天後)就不再給一秒一段的清單，改請 yt-dlp 只抓那幾秒
        url = meta.get('webpage_url') or a.src
        for at in a.at:
            out = os.path.join(a.out, f'{int(at)}.mp4')
            for n in range(3):  # YouTube 偶爾整個請求失敗，重試就好
                r = sp.run(['yt-dlp', '--no-progress', '-f', f'{a.video}+{a.audio}/bv*[height<=720]+ba', '--merge-output-format', 'mp4',
                    '--download-sections', f'*{max(0, at - a.before):g}-{at + a.after:g}',
                    '--force-keyframes-at-cuts', '-o', out, '--force-overwrites', url])
                if r.returncode == 0 and os.path.exists(out):
                    break
            else:
                sys.exit('yt-dlp 三次都失敗：' + out)
            print(out)
        return
    tmp = os.path.join(a.out, '.frags')
    os.makedirs(tmp, exist_ok=True)
    for at in a.at:
        parts = {}
        for k in (a.video, a.audio):
            f = fm[k]
            starts = frag_index(f['fragments'])
            idx = [i for i, s in enumerate(starts) if at - a.before <= s < at + a.after]
            base = f.get('fragment_base_url') or ''
            jobs = [(base + f['fragments'][i].get('url', f['fragments'][i].get('path', '')),
                     os.path.join(tmp, f'{k}_{i}.frag')) for i in idx]
            with cf.ThreadPoolExecutor(14) as ex:
                list(ex.map(lambda j: get(*j), jobs))
            joined = os.path.join(tmp, f'{k}_{int(at)}.joined')
            with open(joined, 'wb') as o:
                for n, (_, p) in enumerate(jobs):
                    b = open(p, 'rb').read()
                    if n:
                        b = b[b.index(b'moof') - 4:]
                    o.write(b)
            parts[k] = joined
        out = os.path.join(a.out, f'{int(at)}.mp4')
        sp.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', parts[a.video], '-i', parts[a.audio],
                '-c', 'copy', out], check=True)
        print(out)


if __name__ == '__main__':
    main()
