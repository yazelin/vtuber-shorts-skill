#!/usr/bin/env python3
"""抓一段裡每個字的開口時間，用來對齊字幕分句與決定答案起訖。

用法: python3 words.py <片段.mp4> <從第幾秒> <到第幾秒> [--prompt "人名，角色名。"] [--model 路徑或名稱]
印出 (秒數, 字)，秒數是片段內的時間。initial_prompt 放會出現的人名，專有名詞才會寫對。
"""
import argparse, os
import torch, whisper

ap = argparse.ArgumentParser()
ap.add_argument('clip')
ap.add_argument('start', type=float)
ap.add_argument('end', type=float)
ap.add_argument('--prompt', default=None)
ap.add_argument('--model', default=os.path.expanduser('~/.cache/whisper/large-v3-turbo.pt'))
a = ap.parse_args()
torch.set_num_threads(4)
m = whisper.load_model(a.model if os.path.exists(a.model) else 'large-v3-turbo')
x = whisper.load_audio(a.clip)[int(16000 * a.start):int(16000 * a.end)]
r = m.transcribe(x, language='zh', initial_prompt=a.prompt, word_timestamps=True,
                 beam_size=5, temperature=0, condition_on_previous_text=False)
for s in r['segments']:
    for w in s['words']:
        print(f"{float(w['start']) + a.start:7.2f} {float(w['end']) + a.start:7.2f} {w['word']}")
