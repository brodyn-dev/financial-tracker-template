# Demo video

`where-did-my-money-go.mp4` is a 37-second vertical (9:16, 1080x1920) product video with original music.
It was built entirely from **fake demo data** and screenshots of this dashboard.

Rebuild it (needs Python, Pillow, numpy, ffmpeg and Microsoft Edge):

```powershell
python video/make_demo_ledger.py        # fake ledger + demo dashboard in video/demo_root/ (isolated from your real data)
# serve video/demo_root/dashboard on port 8790, e.g. python -m http.server 8790 --directory video/demo_root/dashboard
python video/capture_shots.py           # phone-size screenshots -> video/shots/ (on Windows run from PowerShell, not Git Bash)
python video/make_music.py              # original synthesized soundtrack -> video/out/music.wav
python video/render_all.py              # frames -> video/out/where_did_my_money_go.mp4 (mux the music with ffmpeg)
```

The soundtrack is synthesized by `make_music.py` (no samples, no third-party tracks), so it carries no copyright claims.
Fonts used in the render are system fonts (Segoe UI); the dashboard screenshots use the bundled DM Sans.
