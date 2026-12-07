# Step 3:
#  a) cut every pose out of its magenta background -> cut/<letter>.png (transparent, trimmed, thin light outline)
#  b) find when every word is spoken (faster-whisper) -> vo/words.json, so subtitles and effects follow the voice
# Your images in poses/ are only read, never changed.
import json, subprocess, numpy as np
from pathlib import Path
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
CUT = HERE / 'cut'; CUT.mkdir(exist_ok=True)
S = json.loads((HERE / 'script.json').read_text(encoding='utf-8'))

def cutout(src):
    a = np.asarray(Image.open(src).convert('RGB')).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mag = np.minimum(r, b) - g                                   # magenta-ness: R and B high, G low
    alpha = np.clip(1 - (mag - 90) / 110, 0, 1)
    spill = np.clip(np.minimum(r, b) - g, 0, None) * np.clip(1.2 - alpha, 0, 1)   # pink fringe on the edges
    rgb = np.stack([r - spill * 0.75, g, b - spill * 0.75], -1).clip(0, 255).astype(np.uint8)
    A = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    im = Image.fromarray(rgb).convert('RGBA'); im.putalpha(A)
    ol = A.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.5))    # sticker-style outline
    base = Image.new('RGBA', im.size, (235, 232, 225, 0)); base.putalpha(ol.point(lambda v: int(v * 0.55)))
    out = Image.alpha_composite(base, im)
    return out.crop(out.getbbox())

for k, f in S['poses'].items():
    c = cutout(HERE / 'poses' / f); c.save(CUT / f'{k}.png'); print('pose', k, c.size)

from faster_whisper import WhisperModel
m = WhisperModel('small', device='cpu', compute_type='int8')
lines = json.loads((HERE / 'vo' / 'lines.json').read_text(encoding='utf-8'))
res = []
for L in lines:
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(HERE / L['wav']), '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True).stdout
    segs, _ = m.transcribe(np.frombuffer(pcm, np.float32), language='en', word_timestamps=True)
    ws = [dict(w=w.word.strip(), s=round(w.start, 3), e=round(w.end, 3)) for s in segs for w in s.words]
    res.append(ws); print(L['i'], ' '.join(w['w'] for w in ws))
(HERE / 'vo' / 'words.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
