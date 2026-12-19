"""Download official CEC evaluator archives. Third-party material retains its terms."""
import concurrent.futures, hashlib, io, json, pathlib, urllib.request, zipfile
SOURCES = {
 '2014': 'https://raw.githubusercontent.com/P-N-Suganthan/CEC2014/master/cec14-c-code.zip',
 '2017': 'https://raw.githubusercontent.com/P-N-Suganthan/CEC2017-BoundContrained/master/CEC17_fast_pow-C%2B%2B.zip',
 '2019': 'https://raw.githubusercontent.com/P-N-Suganthan/CEC2019/master/C%20version.zip',
 '2020': 'https://raw.githubusercontent.com/P-N-Suganthan/2020-Bound-Constrained-Opt-Benchmark/master/Software.zip',
 '2022': 'https://raw.githubusercontent.com/P-N-Suganthan/2022-SO-BO/main/CEC2022.zip',
}
def download(item, root):
 year,url=item; target=root/year;target.mkdir(parents=True,exist_ok=True)
 raw=urllib.request.urlopen(url,timeout=120).read()
 lock=pathlib.Path(__file__).with_name('benchmark_sources_lock.json')
 if lock.exists():
  expected=next(x['sha256'] for x in json.loads(lock.read_text()) if x['year']==year)
  if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('Official archive changed: '+year+'; review provenance before continuing')
 (target/'official_archive.zip').write_bytes(raw)
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  for name in z.namelist():
   if pathlib.PurePosixPath(name).is_absolute() or '..' in pathlib.PurePosixPath(name).parts:
    raise ValueError('Unsafe archive path')
  z.extractall(target)
 record={'year':year,'url':url,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
 (target/'download_provenance.json').write_text(json.dumps(record,indent=2))
 print(year,'downloaded',len(raw),flush=True);return record
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--destination',default='benchmarks');a=p.parse_args()
 root=pathlib.Path(a.destination);root.mkdir(parents=True,exist_ok=True)
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
  records=list(ex.map(lambda item:download(item,root),SOURCES.items()))
 (root/'provenance.json').write_text(json.dumps(records,indent=2))
