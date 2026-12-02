# Split one ElevenLabs take into lines at its N-1 longest pauses, trim, normalise, save as mp3.
import re, subprocess, sys, os
src, key, n_steps, n_loop, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
n = n_steps + n_loop
log = subprocess.run(['ffmpeg', '-hide_banner', '-i', src, '-af', 'silencedetect=noise=-40dB:d=0.3', '-f', 'null', '-'],
                     capture_output=True, text=True).stderr
dur = float(re.search(r'Duration: (\d+):(\d+):([\d.]+)', log).expand(r'\1*3600+\2*60+\3').replace('*', ' ').split('+')[0].split()[0]) * 3600 if False else None
h, m, s = re.search(r'Duration: (\d+):(\d+):([\d.]+)', log).groups(); dur = int(h) * 3600 + int(m) * 60 + float(s)
starts = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', log)]
ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', log)]
sil = list(zip(starts, ends + [dur] * (len(starts) - len(ends))))
# leading / trailing silence
lead = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
tail = sil[-1][0] if sil and sil[-1][1] >= dur - 0.05 else dur
inner = [x for x in sil if x[0] > lead + 0.01 and x[1] < tail - 0.01]
gaps = sorted(sorted(inner, key=lambda x: x[1] - x[0], reverse=True)[: n - 1])
if len(gaps) != n - 1:
    sys.exit(f'{key}: found {len(gaps)} pauses, need {n - 1}')
longest_short = sorted((x[1] - x[0] for x in inner if x not in gaps), reverse=True)[:1]
print(key, 'line pauses', round(min(g[1] - g[0] for g in gaps), 2), '- longest pause inside a line', round(longest_short[0], 2) if longest_short else 0)
bounds = [lead] + [v for g in gaps for v in g] + [tail]
os.makedirs(out, exist_ok=True)
for i in range(n):
    a, b = max(0, bounds[2 * i] - 0.06), min(dur, bounds[2 * i + 1] + 0.12)
    name = f'{key}-s{i + 1:02d}.mp3' if i < n_steps else f'{key}-l{i - n_steps + 1:02d}.mp3'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{a:.3f}', '-to', f'{b:.3f}', '-i', src,
                    '-af', 'afade=t=in:d=0.02,areverse,afade=t=in:d=0.06,areverse,loudnorm=I=-17:TP=-1.5:LRA=11',
                    '-ac', '1', '-ar', '44100', '-b:a', '80k', os.path.join(out, name)], check=True)
    print(f'  {name} {b - a:.1f}s')
