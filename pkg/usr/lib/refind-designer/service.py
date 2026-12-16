#!/usr/bin/python3 -I
import os,sys,re,hashlib,subprocess,tempfile,shutil,fcntl,json
from pathlib import Path
from PIL import Image
BASE=Path(__file__).parent
STATE=Path('/var/lib/refind-designer')
START=b'# BEGIN refind-designer v1'
END=b'# END refind-designer v1'
def check(ok,msg):
    if not ok: raise ValueError(msg)
def targets():
    result=[]
    for mount in map(Path,('/boot/efi','/efi','/boot')):
        if mount.resolve()!=mount or not mount.is_mount(): continue
        fs=subprocess.check_output(['/usr/bin/findmnt','-nro','FSTYPE','-M',str(mount)],text=True).strip()
        if fs!='vfat': continue
        for d in ('refind','BOOT'):
            p=mount/'EFI'/d
            if (p/'refind.conf').is_file() and any(x.suffix.lower()=='.efi' and x.stem.lower().startswith(('refind','boot')) for x in p.iterdir()):
                result.append(p)
    return result
def digest(b):return hashlib.sha256(b).hexdigest()
def atomic(p,data):
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as t:
        tmp=Path(t.name)
        try:
            t.write(data); t.flush(); os.fsync(t.fileno()); t.close()
            os.replace(tmp,p)
            fd=os.open(p.parent,os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
        finally:tmp.unlink(missing_ok=True)
def split(data):
    if START not in data and END not in data:return data,b''
    a,sep,b=data.partition(START)
    check(data.count(START)==data.count(END)==1 and b.strip().endswith(END) and a.endswith(b'\n'),'Konfigurationen er ændret manuelt. Ingen linjer er fjernet.')
    return a[:-1],b
def snapshot(p):
    cfg=p/'refind.conf'
    check(0<cfg.stat().st_size<2000000,'Uventet størrelse på refind.conf.')
    data=cfg.read_bytes()
    check(b'\0' not in data,'Filens tegnsæt understøttes ikke.')
    orig,block=split(data)
    back=STATE/(digest(str(p).encode())+'.bak')
    return data,orig,block,back
import io,time
BACKGROUNDS=['sea','sun','pine','forest','orbit','mist']
LOADERS={'Linux Mint / Ubuntu':['ubuntu/grubx64.efi','ubuntu/shimx64.efi','linuxmint/grubx64.efi'],'Windows':['Microsoft/Boot/bootmgfw.efi'],'Debian':['debian/grubx64.efi','debian/shimx64.efi'],'Fedora':['fedora/grubx64.efi','fedora/shimx64.efi'],'macOS':['APPLE/BOOT/BOOTX64.EFI'],'Linux (systemd)':['systemd/systemd-bootx64.efi']}
def detected(p):
    groups={k:['/EFI/'+f for f in files if (p.parent/f).is_file()] for k,files in LOADERS.items()}
    if (p.parent.parent/'System/Library/CoreServices/boot.efi').is_file():groups['macOS']=['/System/Library/CoreServices/boot.efi']
    return {k:v for k,v in groups.items() if v}
def history(back):return sorted(back.parent.glob(back.stem+'-*.conf'),reverse=True)
import base64
NAMES={'linuxmint':['linuxmint','mint'],'mac':['mac','macos','osx'],'win8':['win','win8','win10','win11'],'linux':['linux'],'ubuntu':['ubuntu'],'debian':['debian'],'fedora':['fedora']}
def icon_cache(block):
    match=re.search(rb'(?m)^icons_dir rd-design-v1/(set-[0-9a-f]{24})$',block)
    if match:
        f=STATE/match[1].decode()
        if f.is_file() and f.stat().st_size<700000 and digest(f.read_bytes())[:24]==f.name[4:]:
            return json.loads(f.read_bytes())
    return {}
def info(p):
    data,orig,b,back=snapshot(p)
    m=re.findall(rb'(?im)^[ \t]*timeout[ \t=]+([0-9]{1,3})\b',data)
    systems=detected(p)
    hidden=[k for k,paths in systems.items() if any(path.encode() in b for path in paths)]
    return dict(custom=icon_cache(b),hidden=hidden,path=str(p),sha=digest(data),backup=back.exists(),time=int(m[-1]) if m else 20,systems=systems,copies=[x.name.split('-')[-1][:-5] for x in history(back)],rotation=b'/cycle.png' in b)
def rotate(p):
    if not info(p)['rotation']:return
    f=p/'rd-design-v1'/'cycle.png'
    if not (f.parent/'.designer').is_file():return
    current=f.read_bytes() if f.exists() and f.stat().st_size<1000000 else b''
    images=[(BASE/(k+'.png')).read_bytes() for k in BACKGROUNDS]
    atomic(f,images[(images.index(current)+1)%len(images)] if current in images else images[0])
def apply(p,sha,action,params,stream):
    data,orig,block,back=snapshot(p)
    check(sha==digest(data),'Indstillingerne er ændret. Hent dem igen.')
    folder=p/'rd-design-v1'
    files={}
    if action=='restore':
        saved=back.read_bytes() if params==['first'] else next((f.read_bytes() for f in history(back) if params==[f.name.split('-')[-1][:-5]]),None)
        check(saved and split(saved)[0]==orig,'Grundindstillingerne er ændret. Gendannelse afbrudt.')
        new=saved
    else:
        check(action=='save' and len(params)==1,'Ukendt handling.')
        opts=json.loads(params[0])
        rules={'icons_dir':{'dark':'rd-design-v1/dark','light':'rd-design-v1/light','system':'icons'},
               'big_icon_size':{str(x):str(x) for x in (64,96,128,160,192,256)},
               'resolution':{v:v.replace('x',' ') for v in ['1024x768','1280x800','1440x900','1920x1080','1920x1200','2560x1600']},
               'hideui':{'label':'label'},
               'timeout':{str(x):str(x) for x in range(1000)},
               'default_selection':{x:x for x in ['Microsoft','Windows','macOS','Linux','ubuntu','Debian','Fedora','vmlinuz','+']}}
        old={}
        for line in block.splitlines():
            if not line.strip() or line==END:continue
            key,_,val=line.decode().partition(' ')
            check(key in [*rules,'banner','banner_scale','dont_scan_files'] and val and key not in old,'Ukendt ændring i appens indstillinger.')
            old[key]=val
        custom=opts.pop('custom',[])
        if opts.get('icons_dir')=='custom':
            check(isinstance(custom,list) and 0<len(custom)<=len(NAMES) and len(set(custom))==len(custom) and all(k in NAMES for k in custom),'Ugyldigt ikonsæt.')
            cache={}
            for key in custom:
                pixels=stream.read(65536)
                check(len(pixels)==65536 and any(pixels[3::4]),'Ikon mangler eller er helt gennemsigtigt.')
                cache[key]=base64.b64encode(pixels).decode()
            payload=json.dumps(cache,sort_keys=True).encode()
            name='set-'+digest(payload)[:24]
            rules['icons_dir']['custom']='rd-design-v1/'+name
            for key in custom:
                out=io.BytesIO()
                Image.frombytes('RGBA',(128,128),base64.b64decode(cache[key])).save(out,'PNG')
                for alias in NAMES[key]:files[name+'/os_'+alias+'.png']=out.getvalue()
            if opts.get('theme')!='photo':check(not stream.read(1),'Ekstra ikondata.')
        check(set(opts)<=set(rules)|{'theme','hidden'},'Ukendt indstilling.')
        for key,allowed in rules.items():
            value=opts.get(key,'keep')
            if value=='keep':continue
            if value=='original':old.pop(key,None);continue
            check(value in allowed,'Ugyldigt valg for '+key)
            old[key]=allowed[value]
        ic=opts.get('icons_dir')
        if ic in ('dark','light'):
            for f in (BASE/ic).glob('*.png'):files[ic+'/'+f.name]=f.read_bytes()
        if 'hidden' in opts:
            hide=opts['hidden'];groups=detected(p)
            check(isinstance(hide,list) and len(hide)<=8 and all(x in groups for x in hide) and (not hide or set(groups)-set(hide)),'Behold mindst ét fundet system.')
            old.pop('dont_scan_files',None)
            if hide:
                excluded=[v for x in hide for v in groups[x]]
                old['dont_scan_files']='+ '+','.join(excluded)
        for system,paths in detected(p).items():
            if any(path in old.get('dont_scan_files','') for path in paths):
                check(old.get('default_selection','?').lower() not in (system+' '+str(paths)).lower(),'Det valgte standardsystem er skjult.')
        theme=opts.get('theme','keep')
        if theme!='keep':
            old.pop('banner',None);old.pop('banner_scale',None)
            if theme!='original':
                if theme=='photo':
                    raw=stream.read(6912001);check(len(raw)==6912000,'Billedet blev ikke overført korrekt.')
                    buf=io.BytesIO();Image.frombytes('RGB',(1920,1200),raw).save(buf,'PNG')
                    img=buf.getvalue();name='user-'+digest(img)[:24]
                else:
                    check(theme in BACKGROUNDS+['cycle'],'Ukendt baggrund.')
                    img=(BASE/(('sea' if theme=='cycle' else theme)+'.png')).read_bytes();name=theme
                files[name+'.png']=img
                old['banner']='rd-design-v1/'+name+'.png';old['banner_scale']='fillscreen'
        lines=[(k+' '+v).encode() for k,v in old.items()]
        new=orig+b'\n'+b'\n'.join([START,*lines,END])+b'\n' if lines else orig
    check(new!=data,'Ingen nye ændringer.')
    check(len(new)<2000000 and split(new)[0]==orig,'Ugyldig konfiguration.')
    check(not folder.exists() or (folder/'.designer').is_file(),'Designmappen er allerede i brug.')
    check(shutil.disk_usage(p).free>sum(map(len,files.values()))+len(new)+4*1024**2,'Der mangler plads på EFI-partitionen.')
    if not back.exists():atomic(back,orig)
    if action=='save' and opts.get('icons_dir')=='custom':atomic(STATE/('set-'+digest(payload)[:24]),payload)
    if files:
        folder.mkdir(exist_ok=True);atomic(folder/'.designer',b'1')
        for name,content in files.items():
            dest=folder/name;dest.parent.mkdir(exist_ok=True);atomic(dest,content)
    if b'/cycle.png' in split(new)[1]:atomic(STATE/'rotate',b'1')
    check((p/'refind.conf').read_bytes()==data,'Konfigurationen blev ændret imens.')
    atomic(STATE/(back.stem+'-'+str(time.time_ns())+'.conf'),data)
    atomic(p/'refind.conf',new)
    check((p/'refind.conf').read_bytes()==new,'Kunne ikke bekræfte ændringen.')
    for f in history(back)[10:]:
        unused=re.findall(rb'rd-design-v1/(user-[0-9a-f]{24}\.png)',f.read_bytes())
        f.unlink(missing_ok=True)
        for name in unused:
            if name in new or name in back.read_bytes() or any(name in c.read_bytes() for c in history(back)):continue
            img=folder/name.decode()
            if img.exists() and img.stat().st_size<8000000 and digest(img.read_bytes())[:24]==img.stem[5:]:img.unlink()
    return info(p)
def main():
    check(os.geteuid()==0,'Administratoradgang kræves.')
    STATE.mkdir(mode=0o700,exist_ok=True)
    with (STATE/'lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        ps=targets()
        if sys.argv[1:]==["rotate"]:
            for p in ps:rotate(p)
            return True
        if sys.argv[1:] == ['scan']:return [info(p) for p in ps]
        action,path,sha,*params=sys.argv[1:]
        check(Path(path) in ps,'Installationen blev ikke fundet.')
        return apply(Path(path),sha,action,params,sys.stdin.buffer)
if __name__=='__main__':
    try:print(json.dumps(main()))
    except Exception as e:print(json.dumps(dict(error=str(e))))
