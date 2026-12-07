"""Find, preview and add sound effects from Openverse (api.openverse.org) to the aashish-cooks sound catalog.

  search  "WORDS" [--max-sec 8] [--n 10] [--fetch DIR]
          list matching sounds with licence, length and creator; --fetch downloads the previews to DIR
          so earshot can rank them by ear (earshot rank "WORDS" DIR).
  get     ID --name NAME --role ROLE [--gain -6] [--trim START,END] [--peak auto|SECONDS]
          re-checks the licence, downloads the file into sfx/openverse/, trims it, adds it to sfx/sfx.json
          and writes its credit line to sfx/openverse/CREDITS.md.
  credits RENDER.cues.json
          the attribution lines a finished reel must carry (sounds under CC BY need a credit in the post).

Licences: only CC0, Public Domain Mark and CC BY are accepted (commercial use and editing allowed; CC BY needs a
credit). NC (non-commercial), ND (no edits: trimming and mixing are edits) and SA (share-alike) are refused.
Anonymous API use: 100 requests a minute, 1000 a day. Standard library only.
"""
import argparse, json, pathlib, re, shutil, subprocess, sys, tempfile, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
API = 'https://api.openverse.org/v1/audio/'
UA = {'User-Agent': 'aashish-cooks-sfx/1.0'}
SAFE = {'cc0', 'pdm', 'by'}          # commercial + modification allowed; 'by' needs attribution
ROLES = ('move', 'pop', 'type', 'cook', 'tick', 'done', 'notify', 'money', 'warn', 'wow', 'curiosity', 'reveal',
         'shock', 'funny-reveal', 'meme')


def _get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def licence_ok(item):
    """(ok, why). The only gate: never download or use a sound this refuses."""
    lic = (item.get('license') or '').lower()
    if lic in SAFE:
        return True, 'credit required' if lic == 'by' else 'no credit needed'
    return False, f'licence {lic or "unknown"} is not allowed (only cc0, pdm, by)'


def search(q, n=10, max_sec=None):
    params = {'q': q, 'page_size': 20, 'mature': 'false', 'license': ','.join(sorted(SAFE))}
    # shortcut: the API's category=sound_effect filter returns nothing for Freesound items (category is null),
    # so length is filtered here instead; switch to the API filter if Openverse fills category in
    out, page = [], 1
    while len(out) < n and page <= 3:
        params['page'] = page
        d = _get(API + '?' + urllib.parse.urlencode(params))
        for it in d.get('results', []):
            sec = (it.get('duration') or 0) / 1000
            if max_sec and (not sec or sec > max_sec):
                continue
            if it.get('mature'):
                continue
            out.append(it)
        if page >= d.get('page_count', 1):
            break
        page += 1
    return out[:n]


def _ext(it):
    return (it.get('filetype') or pathlib.Path(urllib.parse.urlparse(it['url']).path).suffix.lstrip('.') or 'mp3').lower()


def _download(url, dest):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, 'wb') as f:
        shutil.copyfileobj(r, f)


def cmd_search(a):
    items = search(a.words, a.n, a.max_sec)
    if not items:
        print('no results; try other words (name the sound: "whoosh", "camera shutter", "paper slide")'); return
    if a.fetch:
        pathlib.Path(a.fetch).mkdir(parents=True, exist_ok=True)
    for it in items:
        ok, why = licence_ok(it)
        sec = (it.get('duration') or 0) / 1000
        tags = ', '.join(t['name'] for t in (it.get('tags') or [])[:6])
        print(f'{it["id"]}  {sec:5.2f}s  {it["license"]} {it.get("license_version") or ""}  {"OK" if ok else "REFUSED"} ({why})')
        print(f'    "{it["title"]}" by {it.get("creator")} [{it.get("source")}]  tags: {tags}')
        print(f'    preview: {it["url"]}')
        if a.fetch and ok:
            dest = pathlib.Path(a.fetch) / f'{it["id"]}.{_ext(it)}'
            if not dest.exists():
                try: _download(it['url'], dest)
                except Exception as e: print(f'    download failed: {e}')
    if a.fetch:
        print(f'\npreviews in {a.fetch}; rank them by ear: earshot rank "{a.words}" {a.fetch} --top 5')


def cmd_get(a):
    it = _get(API + urllib.parse.quote(a.id) + '/')
    ok, why = licence_ok(it)
    if not ok:
        sys.exit(f'refused: {why}. Pick another sound.')
    if a.role not in ROLES:
        sys.exit(f'role must be one of: {", ".join(ROLES)}')
    sfx = ROOT / 'sfx'
    cat_path = sfx / 'sfx.json'
    cat = json.loads(cat_path.read_text())
    if a.name in cat['sounds'] and not cat['sounds'][a.name].get('openverse'):
        sys.exit(f'"{a.name}" is already a built-in sound; choose another name (built-ins are never replaced)')
    folder = sfx / 'openverse'; folder.mkdir(exist_ok=True)
    safe = re.sub(r'[^a-z0-9-]+', '-', a.name.lower()).strip('-')
    with tempfile.TemporaryDirectory() as td:
        raw = pathlib.Path(td) / f'raw.{_ext(it)}'
        _download(it['url'], raw)
        dest = folder / f'{safe}.{_ext(it)}'
        if a.trim:
            s, e = (float(v) for v in a.trim.split(','))
            dest = folder / f'{safe}.wav'
            r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(raw), '-ss', f'{s:.3f}', '-to', f'{e:.3f}',
                                '-af', 'afade=t=in:d=0.005,areverse,afade=t=in:d=0.02,areverse', str(dest)],
                               capture_output=True, text=True)
            if r.returncode: sys.exit(r.stderr[-800:])
        else:
            shutil.copy(raw, dest)
    entry = {'file': f'openverse/{dest.name}', 'role': a.role, 'gain': a.gain,
             'openverse': {'id': it['id'], 'title': it['title'], 'creator': it.get('creator'),
                           'license': it['license'], 'license_version': it.get('license_version'),
                           'license_url': it.get('license_url'), 'landing': it.get('foreign_landing_url'),
                           'attribution': it.get('attribution'), 'credit': it['license'] == 'by',
                           'trim': a.trim}}
    if a.peak:
        entry['peak'] = a.peak if a.peak == 'auto' else float(a.peak)
    if a.max:
        entry['max'] = a.max
    cat['sounds'][a.name] = entry
    cat_path.write_text(json.dumps(cat, indent=1, ensure_ascii=False) + '\n')
    credits = folder / 'CREDITS.md'
    head = '# Openverse sounds\n\nEvery sound here was checked: CC0, Public Domain Mark or CC BY only. CC BY sounds need the credit line in the post caption or description.\n\n'
    lines = credits.read_text() if credits.exists() else head
    line = f'- `{a.name}` ({dest.name}): {it.get("attribution")} Source: {it.get("foreign_landing_url")}\n'
    if line not in lines:
        credits.write_text(lines + line)
    print(f'added "{a.name}" -> sfx/openverse/{dest.name} (role {a.role}, gain {a.gain} dB, {it["license"]}: {why})')
    if it['license'] == 'by':
        print(f'CREDIT IN THE POST: {it.get("attribution")}')


def cmd_credits(a):
    cues = json.loads(pathlib.Path(a.cues).read_text())
    used = {e.get('id') for e in cues.get('events', []) if e.get('id')}
    cat = json.loads((ROOT / 'sfx' / 'sfx.json').read_text())['sounds']
    lines = [cat[n]['openverse']['attribution'] for n in sorted(used)
             if n in cat and cat[n].get('openverse', {}).get('credit')]
    print('\n'.join(f'Sound: {l}' for l in lines) if lines else 'no credits needed (no CC BY sounds in this reel)')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    s = sp.add_parser('search'); s.add_argument('words'); s.add_argument('--n', type=int, default=10)
    s.add_argument('--max-sec', type=float, default=8); s.add_argument('--fetch')
    g = sp.add_parser('get'); g.add_argument('id'); g.add_argument('--name', required=True)
    g.add_argument('--role', required=True); g.add_argument('--gain', type=float, default=-6)
    g.add_argument('--trim'); g.add_argument('--peak'); g.add_argument('--max', type=float)
    c = sp.add_parser('credits'); c.add_argument('cues')
    a = ap.parse_args()
    {'search': cmd_search, 'get': cmd_get, 'credits': cmd_credits}[a.cmd](a)


if __name__ == '__main__':
    main()
