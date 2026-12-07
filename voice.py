# Step 2: voice every line of script.json with ElevenLabs. Writes vo/NN.mp3 and vo/lines.json.
# Your API key goes into the environment variable ELEVENLABS_API_KEY (never into this file).
# Lines that already have an mp3 are skipped, so to redo one line just delete its mp3 and run again.
import os, json, sys, subprocess, urllib.request, urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
VO = HERE / 'vo'; VO.mkdir(exist_ok=True)
S = json.loads((HERE / 'script.json').read_text(encoding='utf-8'))

key = os.environ.get('ELEVENLABS_API_KEY')
if not key and sys.platform == 'win32':          # a variable set with setx is visible only in new windows; read it directly
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k: key = winreg.QueryValueEx(k, 'ELEVENLABS_API_KEY')[0]
    except OSError: pass

out = []
for i, L in enumerate(S['lines']):
    f = VO / f'{i:02d}.mp3'
    if not f.exists():
        if not key: sys.exit('Set ELEVENLABS_API_KEY first (see README, step 2).')
        req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{S['voice_id']}?output_format=mp3_44100_128",
            data=json.dumps({'text': L['tts'], 'model_id': S.get('model_id', 'eleven_v3')}).encode(),
            headers={'xi-api-key': key, 'Content-Type': 'application/json'})
        try:
            f.write_bytes(urllib.request.urlopen(req, timeout=120).read())
        except urllib.error.HTTPError as e:
            sys.exit(f'ElevenLabs error on line {i}: {e.code} {e.read()[:300]!r}')
    dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(f)]))
    out.append(dict(i=i, scene=L['scene'], text=L['tts'], sub=L['sub'], gap=L.get('gap', 0.22), wav=f'vo/{i:02d}.mp3', dur=round(dur, 3)))
    print(i, round(dur, 2), L['tts'])
(VO / 'lines.json').write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding='utf-8')
print('characters used:', sum(len(L['tts']) for L in S['lines']), '| speech:', round(sum(o['dur'] for o in out), 1), 's')
