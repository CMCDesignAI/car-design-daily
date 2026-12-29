#!/usr/bin/env python3
"""Fetch and deduplicate daily image candidates; cache under a date and source."""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode, unquote
from zoneinfo import ZoneInfo
from PIL import Image, ImageOps
import page_digest

JUNK = re.compile(r'(?i)(?:^|[/_.-])(logos?|icons?|avatars?|headshots?|qr(?:code)?|sprites?|pixels?)(?:[/_.-]|$)')
SIZE = {'w','h','width','height','max-w','max-h','resize','fit','crop','auto','format','quality','q'}
def key(url):
    p=urlsplit(url); path=re.sub(r'/\d+x\d+_\d+_', '/',p.path); path=re.sub(r'/s\d+/','/s/',path,flags=re.I); path=re.sub(r'\.(?:jpe?g|webp)$','.image',path,flags=re.I)
    return urlunsplit((p.scheme,p.netloc.lower(),path,urlencode([(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if k.lower() not in SIZE]),''))
def clean_urls(entries):
    for entry in entries:
        # Split srcset separators without splitting commas embedded in URL paths or queries.
        for part in re.split(r'(?<=\d[wx]),\s*|,\s*(?=https?://|//|file://)|\s+(?=https?://|//|file://)', entry.strip(), flags=re.I):
            u=re.sub(r'\s+(?:\d+w|\d+(?:\.\d+)?x)(?:\s|,|$).*$', '', part.strip(), flags=re.I).strip().rstrip(',')
            if u.startswith('//'): u='https:'+u
            if u: yield u
def score(url):
    p=urlsplit(url); q=dict(parse_qsl(p.query)); nums=[int(v) for k,v in q.items() if k.lower() in ('w','width','max-w') and v.isdigit()]
    return (not bool(re.search(r'/\d+x\d+_\d+_',p.path)), not bool(q.get('fit')=='crop'), max(nums,default=100000), '/s3/' in p.path)
def is_junk(u):
    p=urlsplit(u); path=p.path.lower(); host=(p.hostname or '').lower()
    if JUNK.search(path) or host == 'z.autoimg.cn' or 'userscenter' in host or 'userscenter' in path:
        return True
    if 'carscoops-meta-image-' in path or (host.endswith('looper.com') and '/img/uploads/embed/' in path):
        return True
    m=re.search(r'/([0-9]{2,3})x([0-9]{2,3})_\d?_?autohomecar',path)
    return bool(m and int(m.group(1))<=400)

def download_urls(u):
    p=urlsplit(u)
    if p.hostname and (p.hostname == 'autoimg.cn' or p.hostname.endswith('.autoimg.cn')) and p.scheme == 'http':
        u=urlunsplit(('https',p.netloc,p.path,p.query,p.fragment))
    p=urlsplit(u)
    upgraded=urlunsplit((p.scheme,p.netloc,re.sub(r'/\d+x\d+_\d+_', '/',p.path),p.query,p.fragment))
    return list(dict.fromkeys([upgraded,u]))

def info(path):
    raw=path.read_bytes()
    with Image.open(path) as im:
        im=ImageOps.exif_transpose(im); w,h=im.size; g=im.convert('L').resize((9,8)); pix=list(g.getdata()); dh=sum((pix[y*9+x]>pix[y*9+x+1]) << (y*8+x) for y in range(8) for x in range(8))
    return hashlib.md5(raw).hexdigest(),f'{dh:016x}',[w,h]
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('source'); group=p.add_mutually_exclusive_group(required=True); group.add_argument('--page'); group.add_argument('--list'); group.add_argument('--urls',nargs='+'); group.add_argument('--files',nargs='+', help='local image candidates')
    p.add_argument('--cache',default='/tmp/cdd'); p.add_argument('--date',default=os.environ.get('DIGEST_DATE') or datetime.now(ZoneInfo('Asia/Taipei')).date().isoformat()); p.add_argument('--reuse',action='append',default=[]); p.add_argument('--refresh',action='store_true'); p.add_argument('--retry-failed',action='store_true'); p.add_argument('--max',type=int,default=24); p.add_argument('--sheet'); a=p.parse_args()
    try:
        if not re.fullmatch(r'[\w.-]+',a.source) or a.source in ('.','..') or a.max<0: raise ValueError('invalid source or --max')
        root=Path(a.cache)/a.date; dest=root/'src'/a.source; dest.mkdir(parents=True,exist_ok=True); manifest=dest/'manifest.json'; old=json.loads(manifest.read_text()) if manifest.exists() else {}; records=old.get('urls',{}); pages=root/'pages'; pages.mkdir(parents=True,exist_ok=True)
        if a.page:
            ident=hashlib.sha256(a.page.encode()).hexdigest(); html=pages/(ident+'.html'); listing=pages/(ident+'.json')
            if a.refresh or not html.exists():
                res=subprocess.run(['curl','-fsSL','-m','20','-A',page_digest.UA,a.page],capture_output=True)
                if res.returncode: raise RuntimeError('page fetch failed: '+res.stderr.decode(errors='replace').strip())
                html.write_bytes(res.stdout)
            if a.refresh or not listing.exists(): listing.write_text(json.dumps(page_digest.digest(html.read_bytes(),a.page,0)['images'],ensure_ascii=False,indent=2))
            urls=json.loads(listing.read_text())
        elif a.list: urls=[x.strip() for x in Path(a.list).read_text().splitlines() if x.strip() and not x.lstrip().startswith('#')]
        elif a.files: urls=[Path(x).resolve().as_uri() for x in a.files]
        else: urls=a.urls
        urls=list(clean_urls(urls)); listed=len(urls); groups={}; junk=0
        for u in urls:
            if not u.startswith(('http://','https://','file://')) or is_junk(u): junk+=1; continue
            k=key(u)
            if k not in groups: groups[k]=[]
            groups[k].append(u)
        # Existing manifests provide reliable URL mappings; basename matching is only used when unique.
        reuse={}; names={}
        for d in [str(root/'src'), *a.reuse]:
            base=Path(d)
            for mf in base.rglob('manifest.json'):
                try:
                    for u,r in json.loads(mf.read_text()).get('urls',{}).items():
                        f=Path(r.get('file','')); f=f if f.is_absolute() else mf.parent/f
                        if f.is_file(): reuse[key(u)]=f
                except (OSError,ValueError,TypeError): pass
            for f in (base.rglob('*') if d in a.reuse else []):
                if f.is_file() and f.suffix.lower() in ('.jpg','.jpeg','.png','.webp'):
                    names.setdefault(f.name.lower(),[]).append(f)
        downloaded=hits=dups=skipped_failed=0; candidates=[]; failures=[]
        for k, variants in groups.items():
            u=max(variants,key=score); rec=next((records[x] for x in variants if x in records and records[x].get('file') and (dest/records[x]['file']).is_file()),None); path=None
            if not (a.refresh or a.retry_failed) and records.get(u,{}).get('status') in ('failed','junk'):
                skipped_failed+=1; continue
            if not a.refresh and rec: path=dest/rec['file']; hits+=1
            elif not a.refresh and k in reuse: path=reuse[k]; hits+=1
            elif not a.refresh:
                found=names.get(unquote(urlsplit(u).path.split('/')[-1]).lower(),[])
                if len(found)==1: path=found[0]; hits+=1
            if path is None and u.startswith('file://'):
                path=Path(unquote(urlsplit(u).path)); hits+=1
            if path is None:
                temp=dest/(hashlib.sha256(k.encode()).hexdigest()+'.download')
                errors=[]; invalid=False
                for attempt in download_urls(u):
                    p=urlsplit(attempt); host=p.hostname or ''
                    referer='https://www.autohome.com.cn/' if host.endswith('autoimg.cn') else f'{p.scheme}://{p.netloc}/'
                    res=subprocess.run(['curl','-fsSL','-m','20','-A',page_digest.UA,'-e',referer,'-o',str(temp),attempt],capture_output=True)
                    if not res.returncode:
                        try:
                            info(temp)
                            break
                        except Exception as exc: invalid=True; errors.append(f'{attempt}: invalid image: {exc}')
                    else: errors.append(f'{attempt}: {res.stderr.decode(errors="replace").strip()}')
                    temp.unlink(missing_ok=True)
                else:
                    if invalid:
                        junk+=1
                        for v in variants: records[v]={'status':'junk','junk_at':datetime.now(ZoneInfo('Asia/Taipei')).isoformat()}
                        continue
                    failure={'url':u,'attempts':errors}; failures.append(failure)
                    for v in variants: records[v]={'status':'failed','failed_at':datetime.now(ZoneInfo('Asia/Taipei')).isoformat(),'error':errors}
                    continue
                path=temp; downloaded+=1
            try: md,ph,dims=info(path)
            except Exception: dims=None
            if dims is None or dims[0]<300:
                if path.suffix=='.download': path.unlink(missing_ok=True)
                junk+=1
                for v in variants: records[v]={'status':'junk','junk_at':datetime.now(ZoneInfo('Asia/Taipei')).isoformat()}
                continue
            target=dest/(hashlib.sha256(k.encode()).hexdigest()[:20]+'.img')
            if path!=target: shutil.copy2(path,target)
            if path.suffix=='.download': path.unlink(missing_ok=True)
            item={'file':target.name,'md5':md,'phash':ph,'dims':dims,'status':'candidate'}
            for v in variants: records[v]=item.copy()
            duplicate=next((i for i,c in enumerate(candidates) if md==c[1]['md5'] or (int(ph,16)^int(c[1]['phash'],16)).bit_count()<=3 and abs(dims[0]/dims[1]-c[1]['dims'][0]/c[1]['dims'][1])<0.08),None)
            if duplicate is None: candidates.append((variants,item))
            else:
                dups+=1; prior=candidates[duplicate]
                if dims[0]*dims[1]>prior[1]['dims'][0]*prior[1]['dims'][1]: candidates[duplicate]=(variants,item); discarded=prior
                else: discarded=(variants,item)
                for v in discarded[0]: records[v]['status']='duplicate'
                # Retain fetched bytes for subsequent runs; the manifest marks them duplicate.
        kept=candidates[:a.max] if a.max else candidates
        for variants,item in candidates:
            for v in variants: records[v]['status']='kept' if (variants,item) in kept else 'capped'
            # Capped files remain cached so a later run can raise the limit without refetching.
        manifest.write_text(json.dumps({'source':a.source,'urls':records,'kept':[x[1]['file'] for x in kept], 'failures':failures},ensure_ascii=False,indent=2))
        paths=[str(dest/x[1]['file']) for x in kept]
        print(f'{a.source}: listed={listed} downloaded={downloaded} cache_hits={hits} skipped_failed={skipped_failed} junk={junk} dup_removed={dups+sum(len(x)-1 for x in groups.values())} kept={len(paths)}'); print('\n'.join(paths))
        if failures:
            print(f'Warning: {len(failures)}/{len(groups)} URL groups failed' + (' (large share)' if len(failures)/len(groups)>=0.25 else ''),file=sys.stderr)
            for failure in failures: print(f"  {failure['url']}: {'; '.join(failure['attempts'])}",file=sys.stderr)
        if a.sheet and paths:
            rc=subprocess.call([sys.executable,str(Path(__file__).with_name('sheet.py')),'--cache',a.cache,'--date',a.date,'--out',a.sheet]+paths)
            if rc: return rc
        if failures: return 1
        return 0
    except Exception as exc:
        print(f'Image fetch error: {exc}. Fall back to dl.py or curl and contact_sheet.py.',file=sys.stderr); return 1
if __name__=='__main__': sys.exit(main())
