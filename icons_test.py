exec(open('check.py').read().split(" assert s.info(p)['time']")[0]+"""
 icon=p/'input.png'
 app.Image.new('RGBA',(300,100),(10,240,155,200)).save(icon)
 im=app.read_icon(icon)
 assert im.size==(128,128) and im.getpixel((0,0))[3]==0
 a=im.tobytes()
 names=list(app.SLOTS)
 opts=dict(icons_dir='custom',custom=names,theme='photo')
 reject(lambda:save(opts,a))
 reject(lambda:save(dict(icons_dir='custom',custom=['../bad']),a))
 reject(lambda:save(dict(icons_dir='custom',custom=['mac']),bytes(65536)))
 saved=save(opts,a*len(names)+bytes(6912000))
 custom=app.decode_set(saved['custom'])
 assert len(custom)==7 and custom['mac'].tobytes()==a
 d=next((p/'rd-design-v1').glob('set-*'))
 for key,aliases in s.NAMES.items():
  for alias in aliases:assert app.Image.open(d/('os_'+alias+'.png')).tobytes()==a
 app.preview(app.Image.open('example.png'),'custom',4,128,True,False,custom)
 saved=save(dict(icons_dir='custom',custom=['mac']),a)
 assert list(saved['custom'])==['mac']
 assert len(restore(saved['copies'][0])['custom'])==7
 assert not save(dict(icons_dir='original'))['custom']
 assert restore('first')['time']==14
 print('Custom icons OK')
""")
