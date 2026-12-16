import os,sys,io,tempfile,json
from pathlib import Path
sys.path.insert(0,sys.argv[1] if len(sys.argv)>1 else 'pkg/usr/lib/refind-designer')
import app,service as s
with tempfile.TemporaryDirectory() as td:
 s.STATE=Path(td)/'state';s.STATE.mkdir()
 p=Path(td)/'EFI/refind';p.mkdir(parents=True)
 for path in ('ubuntu/grubx64.efi','Microsoft/Boot/bootmgfw.efi'):
  f=p.parent/path;f.parent.mkdir(parents=True);f.touch()
 cfg=p/'refind.conf';base=b'timeout 14\r\ninclude theme.conf\r\n# test'
 v1=base+b'\n'+s.START+b'\nbanner rd-design-v1/sea.png\nbanner_scale fillscreen\ntimeout 6\n'+s.END+b'\n'
 cfg.write_bytes(v1)
 def save(d,raw=b''):return s.apply(p,s.info(p)['sha'],'save',[json.dumps(d)],io.BytesIO(raw))
 def restore(ts):return s.apply(p,s.info(p)['sha'],'restore',[ts],None)
 def reject(fn):
  d=cfg.read_bytes()
  try:fn()
  except ValueError:pass
  else:raise Exception('unexpected acceptance')
  assert cfg.read_bytes()==d
 assert s.info(p)['time']==6
 result=save(dict(theme='orbit',icons_dir='system',resolution='1440x900',big_icon_size='192',hideui='label',default_selection='ubuntu',hidden=['Windows']))
 assert b'dont_scan_files + /EFI/Microsoft/Boot/bootmgfw.efi' in cfg.read_bytes()
 assert restore(result['copies'][0])['time']==6 and cfg.read_bytes()==v1
 reject(lambda:save(dict(hidden=list(result['systems']))))
 reject(lambda:save(dict(theme='photo')))
 reject(lambda:save(dict(timeout='4\nfoo')))
 reject(lambda:save(dict(resolution='160x80')))
 reject(lambda:s.apply(p,'x','restore',['first'],None))
 save(dict(theme='cycle'));f=p/'rd-design-v1/cycle.png';a=f.read_bytes();s.rotate(p);assert f.read_bytes()!=a
 for t in s.BACKGROUNDS:
  for i in ('light','dark','system'):
   save(dict(theme=t,icons_dir=i,timeout='0'))
   pix=app.preview(app.Image.open(s.BASE/(t+'.png')),i,5,128,True,False)
   if i=='system' and t=='forest':pix.savev('example.png','png',[],[])
 assert len(s.info(p)['copies'])==10
 save(dict(theme='photo'),b'x'*6912000)
 restore('first');assert cfg.read_bytes()==base
 print('Migration, undo, validation, rotation, 18 designs, photo, restore OK')
