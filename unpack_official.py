import zipfile, pathlib, hashlib, json, io, sys
root=pathlib.Path(sys.argv[2] if len(sys.argv)>2 else 'benchmarks')
with zipfile.ZipFile(sys.argv[1]) as z:
 for s in json.loads(pathlib.Path(__file__).with_name('benchmark_sources_lock.json').read_text()):
  y=s['year'];raw=z.read(f'CEC{y}/official_archive.zip')
  assert hashlib.sha256(raw).hexdigest()==s['sha256'],y
  with zipfile.ZipFile(io.BytesIO(raw)) as a:
   assert all(not pathlib.PurePosixPath(n).is_absolute() and '..' not in pathlib.PurePosixPath(n).parts for n in a.namelist())
   a.extractall(root/y)
