#!/usr/bin/env python3
"""Reuse content-addressed contact sheets for a daily batch."""
import argparse, os, hashlib, json, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache', default='/tmp/cdd'); p.add_argument('--date', default=os.environ.get('DIGEST_DATE') or datetime.now(ZoneInfo('Asia/Taipei')).date().isoformat())
    p.add_argument('--out', required=True); p.add_argument('--cols', type=int, default=4); p.add_argument('--thumb', type=int, default=320); p.add_argument('--check-edges', action='store_true'); p.add_argument('inputs', nargs='+')
    a = p.parse_args()
    try:
        if a.cols < 1 or a.thumb < 1: raise ValueError('cols and thumb must be positive')
        # Names and sizes affect labels and metadata in contact_sheet output.
        entries = [(Path(x).name, hashlib.sha256(Path(x).read_bytes()).hexdigest()) for x in a.inputs]
        key = hashlib.sha256(json.dumps([entries,a.cols,a.thumb,a.check_edges, a.inputs if a.check_edges else None],ensure_ascii=False).encode()).hexdigest()
        root = Path(a.cache)/a.date/'sheets'; root.mkdir(parents=True,exist_ok=True)
        index = root/'index.json'; data = json.loads(index.read_text()) if index.exists() else {}
        record = data.get(key); pages = (len(entries)+15)//16
        if record and all((root/x).exists() for x in record['files']):
            print('Sheet cache hit: ' + ', '.join(str(root/x) for x in record['files']))
            if a.check_edges and record.get('records') is not None: print(record['records'])
            return 0
        out = root/(key+'.jpg'); cmd = [sys.executable,str(Path(__file__).with_name('contact_sheet.py')),'--out',str(out),'--cols',str(a.cols),'--thumb',str(a.thumb)]
        if a.check_edges: cmd.append('--check-edges')
        result = subprocess.run(cmd+a.inputs, capture_output=True, text=True)
        if result.returncode: raise RuntimeError(result.stderr.strip())
        files = [out.name]+[out.stem+f'_p{i}.jpg' for i in range(2,pages+1)]
        data[key] = {'files':files, 'records':result.stdout if a.check_edges else None}; index.write_text(json.dumps(data,indent=2))
        # The requested output is a convenient copy; cache hits return the canonical path.
        dest=Path(a.out); dest.parent.mkdir(parents=True,exist_ok=True)
        for i, name in enumerate(files): shutil.copy2(root/name, dest if not i else dest.with_name(dest.stem+f'_p{i+1}.jpg'))
        print(result.stdout, end=''); print(result.stderr, end='', file=sys.stderr)
        print('Sheet stored: '+', '.join(str(root/x) for x in files)); return 0
    except Exception as exc:
        print(f'Sheet error: {exc}. Fall back to contact_sheet.py.',file=sys.stderr); return 1
if __name__ == '__main__': sys.exit(main())
