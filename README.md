# vtuber-shorts

把 AI VTuber 直播回放剪成直式精華短片(YouTube Shorts／Reels)的 skill：觀眾留言一句、角色回一句，做成 1080x1920 短片，上方標題與問題泡泡、中間角色特寫、下方逐句亮字幕。

完整做法見 [SKILL.md](SKILL.md)。

## 安裝

```bash
git clone https://github.com/yazelin/vtuber-shorts-skill ~/vtuber-shorts-skill
ln -s ~/vtuber-shorts-skill ~/.claude/skills/vtuber-shorts
pip install pillow opencv-python openai-whisper
```

另外需要 `ffmpeg`、`yt-dlp`。Codex、Gemini 等其他 agent 直接讀 SKILL.md 照著跑 `scripts/` 裡的腳本即可。

## 腳本

| 腳本 | 做什麼 |
|---|---|
| `scripts/fetch_dash.py` | 只下載回放的幾段，不抓整部 |
| `scripts/sheet.py` | 接觸表，確認角色位置與裁切框 |
| `scripts/words.py` | whisper 逐字時間，決定剪點與字幕分句 |
| `scripts/render.py` | 依 cuts.json 合成短片、封面、縮圖 |
| `scripts/concat.sh` | 同一個梗的幾段接成一支 |
| `scripts/end_tag.py` | 片尾疊頻道帳號字卡，不加長片長 |

## 授權

MIT © 林亞澤

---

<p align="center">
  <a href="https://github.com/yazelin">GitHub</a> ·
  <a href="https://www.facebook.com/yaze.lin.gm">Facebook</a> ·
  <a href="https://buymeacoffee.com/yazelin">請亞澤喝咖啡</a>
</p>
