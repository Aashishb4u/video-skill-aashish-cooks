"""Find where sound effects belong in a video by looking at the picture (cuts and sudden motion).

  sfx_spots.py VIDEO [--out spots.json] [--cut 0.30] [--motion 3.0] [--floor 0.05] [--gap 0.25]

For footage the cook engine did not animate (raw edits, b-roll, screen recordings, another editor's export).
Inside a cook the engine already knows every move to the frame and places its own sounds; there, use this only to
check a finished render. It reads ffmpeg's scene-change score for every frame:
  cut     a hard change of picture (score >= --cut)          -> suggest woosh (fast move) or pop (something lands)
  motion  a sudden burst of movement or a graphic appearing  -> suggest pop (appears) or woosh (moves across)
          (score >= --motion x the local median and >= --floor)
Times are the frame where the change shows. A hit goes on that frame; a whoosh's peak goes on it (sfx.py places
a sound's start, so start a whoosh about 0.1-0.3 s before). The output is earshot's cue format, so the same file
checks sync after the render: earshot timeline OUT.mp4 --cues spots.json
Needs only ffmpeg.
"""
import argparse, json, pathlib, re, statistics, subprocess


def scene_scores(video):
    """[(t, score)] for every frame, on a small copy of the picture (fast)."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(video), '-an', '-vf',
                        "scale=320:-2,select='gte(scene,0)',metadata=print:file=-", '-f', 'null', '-'],
                       capture_output=True, text=True)
    out, t = [], None
    for ln in r.stdout.splitlines():
        m = re.search(r'pts_time:([\d.]+)', ln)
        if m: t = float(m.group(1)); continue
        m = re.search(r'lavfi\.scene_score=([\d.]+)', ln)
        if m and t is not None: out.append((t, float(m.group(1))))
    if not out:
        raise SystemExit('no frames read: ' + r.stderr[-400:])
    return out


def spots(scores, cut=0.30, motion=3.0, gap=0.25, floor=0.05):
    vals = [s for _, s in scores]
    fps = round(len(scores) / max(scores[-1][0], 1e-6))
    win = max(3, fps)                       # about one second of context each side
    ev = []
    for i, (t, s) in enumerate(scores):
        if i == 0: continue                 # frame 0 always scores as a change
        lo, hi = max(0, i - win), min(len(vals), i + win + 1)
        if s < max(vals[max(0, i - 1)], vals[min(len(vals) - 1, i + 1)]):
            continue                        # local peaks only
        med = statistics.median(vals[lo:hi]) or 1e-4
        if s >= cut:
            ev.append({'t': round(t, 3), 'kind': 'cut', 'strength': round(s, 3), 'suggest': 'woosh or pop'})
        elif s >= floor and s >= motion * med:
            ev.append({'t': round(t, 3), 'kind': 'motion', 'strength': round(s / med, 1), 'suggest': 'pop if it appears, woosh if it moves'})
    keep = []                               # one spot per --gap; a cut beats motion, then the stronger
    for e in ev:
        if keep and e['t'] - keep[-1]['t'] < gap:
            k = keep[-1]
            if (e['kind'] == 'cut') > (k['kind'] == 'cut') or (e['kind'] == k['kind'] and e['strength'] > k['strength']):
                keep[-1] = e
            continue
        keep.append(e)
    return {'fps': fps, 'events': keep}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('video'); ap.add_argument('--out')
    ap.add_argument('--cut', type=float, default=0.30); ap.add_argument('--motion', type=float, default=3.0)
    ap.add_argument('--gap', type=float, default=0.25); ap.add_argument('--floor', type=float, default=0.05)
    a = ap.parse_args()
    res = spots(scene_scores(a.video), a.cut, a.motion, a.gap, a.floor)
    out = pathlib.Path(a.out or pathlib.Path(a.video).with_suffix('.spots.json'))
    out.write_text(json.dumps(res, indent=1))
    for e in res['events']:
        print(f'{e["t"]:7.2f}s  {e["kind"]:6s}  {e["strength"]:>6}  {e["suggest"]}')
    print(f'{len(res["events"])} spots -> {out}')


if __name__ == '__main__':
    # self-check on synthetic scores: one hard cut at 1.0 s, one motion burst at 2.0 s, still elsewhere
    sc = [(i / 30, 0.004) for i in range(120)]
    sc[30] = (1.0, 0.8); sc[60] = (2.0, 0.08)
    r = spots(sc)
    assert [(e['t'], e['kind']) for e in r['events']] == [(1.0, 'cut'), (2.0, 'motion')], r
    main()
