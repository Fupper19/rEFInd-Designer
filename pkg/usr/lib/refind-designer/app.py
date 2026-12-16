import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,GLib,GdkPixbuf
from PIL import Image,ImageOps,ImageDraw,ImageFont
import json,subprocess,threading
from pathlib import Path
BASE=Path(__file__).parent
SLOTS={'linuxmint':'Linux Mint','mac':'macOS','win8':'Windows','linux':'Linux','ubuntu':'Ubuntu','debian':'Debian','fedora':'Fedora'}
def read_icon(path):
    with Image.open(path) as src:
        if src.width*src.height>16000000:raise ValueError('Vælg et billede på højst 16 megapixel.')
        im=ImageOps.exif_transpose(src).convert('RGBA')
        if not im.getbbox():raise ValueError('Ikonet er helt gennemsigtigt.')
        return ImageOps.pad(im,(128,128),Image.Resampling.LANCZOS,color=(0,0,0,0))
def decode_set(values):
    result={}
    for k,data in values.items():
        raw=base64.b64decode(data,validate=True)
        if k not in SLOTS or len(raw)!=65536 or not any(raw[3::4]):raise ValueError('Ugyldigt ikon i tema.')
        result[k]=Image.frombytes('RGBA',(128,128),raw)
    return result
def preview(bg,icons,time,size=128,label=True,large=False,custom=None):
    scale=2 if large else 1
    im=bg.resize((560*scale,350*scale),Image.Resampling.LANCZOS)
    draw=ImageDraw.Draw(im,'RGBA')
    side=int(size*.46*scale);gap=14*scale
    x,y=280*scale,164*scale
    draw.rounded_rectangle((x-2*side-gap,y-side//2-gap,x+2*side+gap,y+side//2+gap+(26*scale if label else 0)),20*scale,(9,22,44,154))
    for i,name in enumerate(('linuxmint','mac','win8')):
        path=BASE/icons/('os_'+name+'.png') if icons in ('light','dark') else BASE/('sample-'+name+'.png')
        tile=((custom or {}).get(name) or Image.open(path)).resize((side,side),Image.Resampling.LANCZOS)
        im.paste(tile,(x+(i-1)*(side+gap)-side//2,y-side//2),tile)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14*scale)
    if label:draw.text((x,y+side//2+19*scale),'Linux Mint   ·   '+(str(time)+' sek.' if time else 'Manuelt valg'),anchor='mm',font=font,fill='white')
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(im.tobytes()),GdkPixbuf.Colorspace.RGB,False,8,im.width,im.height,im.width*3)
def combo(items):
    w=Gtk.ComboBoxText()
    for key,label in items:w.append(key,label)
    w.set_active(0)
    return w
def button(title,fn):
    w=Gtk.Button(label=title);w.connect('clicked',fn);return w
from gi.repository import Gdk
from PIL import ImageEnhance
import io,base64,datetime,webbrowser,urllib.request,re
def stack():return Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8,margin=10)
def row():return Gtk.Box(spacing=8)
def label(t):return Gtk.Label(label=t,xalign=0)
initial=[('keep','Behold nuværende'),('original','Brug oprindelig')]
def pairs(v):return [(x,x) for x in v]
class Window(Gtk.Window):
    def __init__(self):
        super().__init__(title='rEFInd Designer 2.1')
        self.set_icon_name('refind-designer');self.connect('destroy',Gtk.main_quit)
        self.custom={};self.thumbs={};self.photo=None;self.items=[];self.controls={};self.hidden=None;self.ready=False
        self.report='rEFInd Designer 2.1.0 · Ingen fejl registreret'
        root=stack();self.add(root)
        bar=row();root.add(bar)
        title=label('');title.set_markup('<span size="x-large" weight="bold">rEFInd Designer</span>   2.1')
        bar.pack_start(title,True,True,0)
        switch=Gtk.CheckButton(label='Mørkt tema')
        settings=Gtk.Settings.get_default()
        switch.set_active(settings.get_property('gtk-application-prefer-dark-theme'))
        switch.connect('toggled',lambda w:settings.set_property('gtk-application-prefer-dark-theme',w.get_active()))
        bar.add(switch);bar.add(button('Find rEFInd',lambda *_:self.runjob(['scan'])))
        self.targets=Gtk.ComboBoxText();self.targets.append_text('Prøvevisning  ·  Vælg Find rEFInd for at hente dine indstillinger');self.targets.set_active(0)
        root.add(self.targets)
        mid=row();root.add(mid)
        book=Gtk.Notebook();book.set_size_request(390,410);mid.add(book)
        design,boot,backup=stack(),stack(),stack()
        for tab,text in [(design,'Design'),(boot,'Opstart'),(backup,'Historik')]:book.append_page(tab,Gtk.Label(label=text))
        panel=stack();book.insert_page(panel,Gtk.Label(label='Ikoner'),1)
        panel.add(label('Vælg et billede til hvert ønsket system.'))
        for key,title in SLOTS.items():
            line=row();panel.add(line)
            thumb=Gtk.Image();thumb.set_size_request(34,34);self.thumbs[key]=thumb;line.add(thumb)
            line.pack_start(label(title),True,True,0)
            line.add(button('Vælg …',lambda w,k=key:self.edit_icon(k)))
            remove=button('Fjern',lambda w,k=key:self.edit_icon(k,True));line.add(remove)
        panel.add(label('Mint kan også bruge Ubuntu- eller Linux-ikonet.'))
        def field(panel,key,title,options):
            w=combo(initial+options);self.controls[key]=w
            panel.add(label(title));panel.add(w);w.connect('changed',self.refresh);return w
        self.theme=field(design,'theme','Baggrund',[('sea','Havblik'),('pine','Skovdis'),('sun','Aftensol'),('forest','Fyrreskov'),('orbit','Stjerneklart'),('mist','Blå bølger'),('cycle','Skift ved hver Mint-start'),('photo','Eget billede')])
        design.add(button('Vælg billede …',self.choose))
        self.light=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,20,160,1);self.light.set_value(100)
        self.light.connect('value-changed',self.refresh)
        design.add(label('Lysstyrke i procent'));design.add(self.light)
        self.icons=field(design,'icons_dir','Ikoner',[('custom','Egne ikoner'),('system','rEFInds systemikoner'),('light','Lyse bogstavikoner'),('dark','Mørke bogstavikoner')])
        field(design,'big_icon_size','Ikonstørrelse i pixel',pairs('64 96 128 160 192 256'.split()))
        field(boot,'default_selection','Standardvalg i menuen',[('+','Sidst valgte system'),('ubuntu','Mint via Ubuntu'),('vmlinuz','Linux-kernen')]+pairs(['Linux','Microsoft','Windows','macOS','Debian','Fedora']))
        field(boot,'resolution','Skærmopløsning',pairs('1024x768 1280x800 1440x900 1920x1080 1920x1200 2560x1600'.split()))
        field(boot,'hideui','Tekst under ikoner',[('label','Skjul tekst')])
        tr=row();boot.add(tr)
        self.timer=Gtk.SpinButton.new_with_range(0,999,1);self.timer.set_value(20)
        self.enabled=Gtk.CheckButton(label='Ventetid i sek.');tr.add(self.enabled);tr.add(self.timer)
        boot.add(label('0 sek. = vent på dit valg'))
        self.manage=button('Vis eller skjul fundne systemer …',self.systems);boot.add(self.manage)
        backup.add(label('Kopi fra før en ændring'))
        self.copies=Gtk.ComboBoxText();backup.add(self.copies)
        self.revert=button('Gendan valgt kopi',lambda *_:self.commit(self.copies.get_active_id()));backup.add(self.revert)
        self.undo=button('Fortryd seneste ændring',lambda *_:self.commit(self.current()['copies'][0]));backup.add(self.undo)
        self.restore=button('Gendan oprindelig opsætning',lambda *_:self.commit('first'));backup.add(self.restore)
        backup.add(Gtk.Separator())
        backup.add(button('Kopiér fejlrapport',self.copyerror));backup.add(button('Søg efter opdatering på GitHub',self.update_app))
        aside=stack();mid.pack_start(aside,True,True,0);self.image=Gtk.Image();aside.add(self.image)
        tools=row();aside.add(tools)
        for t,fn in [('Fuld skærm',self.full),('Gem tema …',lambda *_:self.file(True)),('Åbn tema …',lambda *_:self.file(False))]:tools.pack_start(button(t,fn),True,True,0)
        root.add(label('Eksempel med tre systemer. Faktiske ikoner, menuvalg og placering kan se anderledes ud.'))
        root.add(Gtk.Separator())
        bottom=row();root.add(bottom)
        self.status=label('Ingen ændringer på computeren');bottom.pack_start(self.status,True,True,0)
        self.save=button('Gem ændringer',lambda *_:self.commit(None))
        self.save.get_style_context().add_class('suggested-action');bottom.add(self.save)
        self.enabled.connect('toggled',self.refresh);self.timer.connect('value-changed',self.refresh)
        self.targets.connect('changed',self.selected);self.ready=True;self.refresh();self.show_all()
    def edit_icon(self,key,remove=False):
        if remove:
            if key not in self.custom:return
            del self.custom[key]
        else:
            d=Gtk.FileChooserDialog(title='Ikon til '+SLOTS[key],transient_for=self,action=Gtk.FileChooserAction.OPEN)
            d.add_buttons('Annuller',Gtk.ResponseType.CANCEL,'Åbn',Gtk.ResponseType.OK)
            f=Gtk.FileFilter();f.set_name('PNG, JPEG, WebP, BMP og ICO')
            for ext in ['png','jpg','jpeg','webp','bmp','ico']:
                f.add_pattern('*.'+ext);f.add_pattern('*.'+ext.upper())
            d.add_filter(f);path=d.get_filename() if d.run()==Gtk.ResponseType.OK else None;d.destroy()
            if not path:return
            try:self.custom[key]=read_icon(path)
            except Exception as e:self.message('Kunne ikke åbne ikonet',str(e));return
        self.icons.set_active_id('custom' if self.custom else 'original')
        self.refresh()
    def current(self):
        i=self.targets.get_active()
        return self.items[i] if i>=0 and self.items else {}
    def selected(self,*_):
        rec=self.current()
        if not rec:return
        self.ready=False;self.hidden=None
        self.custom=decode_set(rec.get("custom",{}))
        for w in self.controls.values():w.set_active(0)
        self.light.set_value(100);self.enabled.set_active(False);self.timer.set_value(rec['time'])
        self.copies.remove_all()
        for ts in rec['copies']:self.copies.append(ts,datetime.datetime.fromtimestamp(int(ts)/1e9).strftime('%d.%m.%Y  ·  %H:%M:%S'))
        self.copies.set_active(0);self.ready=True;self.refresh()
    def background(self):
        t=self.theme.get_active_id()
        im=self.photo if t=='photo' and self.photo is not None else Image.open(BASE/((t if t in ['pine','sea','sun','forest','mist','orbit'] else 'sea')+'.png')).convert('RGB')
        return ImageEnhance.Brightness(im).enhance(self.light.get_value()/100) if self.light.get_sensitive() else im
    def render(self,large=False):
        size=self.controls['big_icon_size'].get_active_id()
        return preview(self.background(),self.icons.get_active_id(),self.timer.get_value_as_int(),int(size) if size.isdigit() else 128,self.controls['hideui'].get_active_id()!='label',large,self.custom if self.icons.get_active_id()=='custom' or (self.icons.get_active_id()=='keep' and self.current().get('custom')) else {})
    def refresh(self,*_):
        if not self.ready:return
        rec=self.current();t=self.theme.get_active_id()
        self.light.set_sensitive(t not in ('keep','original','cycle'))
        self.timer.set_sensitive(self.enabled.get_active())
        for key,thumb in self.thumbs.items():
            if key in self.custom:
                data=self.custom[key].resize((32,32),Image.Resampling.LANCZOS).tobytes()
                thumb.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(data),GdkPixbuf.Colorspace.RGB,True,8,32,32,128))
            else:thumb.set_from_icon_name('image-missing-symbolic',Gtk.IconSize.BUTTON)
        self.image.set_from_pixbuf(self.render())
        self.save.set_sensitive(bool(rec) and (t!='photo' or self.photo is not None))
        self.restore.set_sensitive(bool(rec.get('backup')))
        for w in [self.undo,self.revert]:w.set_sensitive(bool(rec.get('copies')))
        self.manage.set_sensitive(bool(rec))
    def full(self,*_):
        win=Gtk.Window(transient_for=self,modal=True);win.fullscreen()
        pix=self.render(True);image=Gtk.Image.new_from_pixbuf(pix);win.add(image)
        def resize(w,rect):
            factor=min(rect.width/pix.get_width(),rect.height/pix.get_height())
            if factor>0:image.set_from_pixbuf(pix.scale_simple(max(1,int(1120*factor)),max(1,int(700*factor)),GdkPixbuf.InterpType.BILINEAR))
        win.connect('size-allocate',resize);win.connect('key-press-event',lambda *_:win.destroy())
        win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK);win.connect('button-press-event',lambda *_:win.destroy());win.show_all()
    def systems(self,*_):
        d=Gtk.Dialog(title='Registrerede EFI-filer',transient_for=self,modal=True)
        d.add_buttons('Annuller',Gtk.ResponseType.CANCEL,'Behold valg',Gtk.ResponseType.OK)
        body=stack();d.get_content_area().add(body)
        body.add(label('Sæt flueben ved de systemer der skal skjules.\nKun kendte filer på den valgte EFI-partition vises.'))
        choices={}
        for name,paths in self.current()['systems'].items():
            w=Gtk.CheckButton(label=name);w.set_active(name in (self.current()['hidden'] if self.hidden is None else self.hidden));body.add(w);choices[name]=w
            for path in paths:body.add(label(path))
        if not choices:body.add(label('Ingen kendte EFI-filer fundet.'))
        body.add(label('Et tomt valg fjerner appens filtre ved næste gemning.'))
        d.show_all()
        if d.run()==Gtk.ResponseType.OK:self.hidden=[name for name,w in choices.items() if w.get_active()]
        d.destroy()
    def copyerror(self,*_):
        clip=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD);clip.set_text(self.report,-1);clip.store();self.status.set_text('Rapport kopieret')
    def update_app(self,*_):
        def work():
            try:
                with urllib.request.urlopen('https://api.github.com/repos/Fupper19/rEFInd-Designer/releases/latest',timeout=10) as r:tag=json.load(r)['tag_name']
                m=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)',tag)
                if m and tuple(map(int,m.groups()))<=(2,1,0):GLib.idle_add(self.message,'Opdatering','Du har allerede nyeste version.')
                else:GLib.idle_add(self.offer,tag)
            except Exception as e:GLib.idle_add(self.message,'Kunne ikke hente udgivelsen','Kontrollér forbindelsen. Projektet har muligvis endnu ingen offentlig udgivelse.\n'+str(e))
        threading.Thread(target=work,daemon=True).start()
    def offer(self,tag):
        if self.message('Åbn GitHub?',str(tag)+' · Hent installationspakken fra udgivelsessiden.',True):webbrowser.open('https://github.com/Fupper19/rEFInd-Designer/releases/latest')
    def file(self,save):
        d=Gtk.FileChooserDialog(title='Designtema',transient_for=self,action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN)
        d.add_buttons('Annuller',Gtk.ResponseType.CANCEL,'Gem' if save else 'Åbn',Gtk.ResponseType.OK)
        if save:d.set_current_name('Mit tema.rdt');d.set_do_overwrite_confirmation(True)
        path=d.get_filename() if d.run()==Gtk.ResponseType.OK else None;d.destroy()
        if not path:return
        try:
            keys=('theme','icons_dir','big_icon_size','hideui')
            if save:
                cfg={k:self.controls[k].get_active_id() for k in keys}
                if cfg['icons_dir']=='custom' or (cfg['icons_dir']=='keep' and self.current().get('custom')):
                    if not self.custom:raise ValueError('Vælg et ikon under Ikoner.')
                    cfg['icons_dir']='custom'
                    cfg['custom']={k:base64.b64encode(im.tobytes()).decode() for k,im in self.custom.items()}
                cfg['light']=int(self.light.get_value())
                if cfg['theme']=='photo':
                    if self.photo is None:raise ValueError('Vælg et billede først.')
                    cfg['pixels']=base64.b64encode(self.photo.tobytes()).decode()
                Path(path).write_text(json.dumps(cfg));self.status.set_text('Tema gemt')
            else:
                if Path(path).stat().st_size>11000000:raise ValueError('For stor fil.')
                cfg=json.loads(Path(path).read_text())
                for k in keys:
                    if cfg[k] not in [r[1] for r in self.controls[k].get_model()]:raise ValueError('Ugyldigt tema.')
                level=int(cfg['light'])
                newicons=decode_set(cfg.get('custom',{}))
                if cfg['icons_dir']=='custom' and not newicons:raise ValueError('Temaet mangler ikoner.')
                if cfg['theme']=='photo':self.photo=Image.frombytes('RGB',(1920,1200),base64.b64decode(cfg['pixels']))
                self.custom=newicons or decode_set(self.current().get("custom",{}))
                for k in keys:self.controls[k].set_active_id(cfg[k])
                self.light.set_value(level);self.refresh();self.status.set_text('Tema indlæst til forhåndsvisning')
        except Exception as e:self.message('Temafejl',str(e))
    def message(self,title,body,confirm=False):
        d=Gtk.MessageDialog(transient_for=self,modal=True,text=title,message_type=Gtk.MessageType.QUESTION if confirm else Gtk.MessageType.INFO,buttons=Gtk.ButtonsType.OK_CANCEL if confirm else Gtk.ButtonsType.OK)
        d.format_secondary_text(body);r=d.run();d.destroy();return r==Gtk.ResponseType.OK
    def choose(self,*_):
        d=Gtk.FileChooserDialog(title='Vælg baggrund',transient_for=self,action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Annuller',Gtk.ResponseType.CANCEL,'Åbn',Gtk.ResponseType.OK)
        f=Gtk.FileFilter();f.set_name('Billeder')
        for mime in ['image/png','image/jpeg','image/webp','image/bmp']:f.add_mime_type(mime)
        d.add_filter(f);path=d.get_filename() if d.run()==Gtk.ResponseType.OK else None;d.destroy()
        if path:
            try:
                with Image.open(path) as im:
                    if im.width*im.height>50000000:raise ValueError('Vælg et billede under 50 megapixel.')
                    self.photo=ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),(1920,1200),Image.Resampling.LANCZOS)
                self.theme.set_active_id('photo');self.refresh()
            except Exception as e:self.message('Billedet kunne ikke åbnes',str(e))
    def commit(self,copy):
        rec=self.current();raw=None
        args=['restore' if copy else 'save',rec['path'],rec['sha']]
        if copy:
            args.append(copy);body='Erstat appens indstillinger med den valgte kopi?'
        else:
            opts={k:w.get_active_id() for k,w in self.controls.items() if w.get_active_id()!='keep'}
            body='\n'.join(w.get_active_text() for k,w in self.controls.items() if k in opts)
            if self.hidden is not None:
                opts['hidden']=self.hidden;body+='\nSkjul · '+(', '.join(self.hidden) or 'Ingen')
            if self.enabled.get_active():
                opts['timeout']=str(self.timer.get_value_as_int());body+='\nVentetid · '+opts['timeout']+' sek.'
            if 'resolution' in opts and opts['resolution']!='original':body+='\nBrug kun en opløsning som firmwaren understøtter.'
            if opts.get('theme')=='photo' or (self.light.get_sensitive() and self.light.get_value()!=100):
                raw=self.background().tobytes();opts['theme']='photo';body+='\nLysstyrke · %d %%'%self.light.get_value()
            if opts.get('icons_dir')=='custom':
                if not self.custom:self.message('Vælg et ikon','Åbn fanen Ikoner og vælg mindst ét billede.');return
                opts['custom']=list(self.custom)
                raw=b''.join(im.tobytes() for im in self.custom.values())+(raw or b'')
                body+='\n'+', '.join(SLOTS[k] for k in self.custom)
            if not opts:self.message('Ingen ændringer','Vælg mindst én ny indstilling.');return
            args.append(json.dumps(opts))
        if self.message('Gendan kopi?' if copy else 'Gem med sikkerhedskopi?',rec['path']+'/refind.conf\n\n'+body,True):self.runjob(args,raw)
    def runjob(self,args,raw=None):
        self.set_sensitive(False);self.status.set_text('Venter på godkendelse …')
        def work():
            try:
                p=subprocess.run(['/usr/bin/pkexec',str(BASE/'service.py'),*args],input=raw or b'',capture_output=True)
                if p.returncode:raise ValueError('Adgang afvist eller annulleret. '+p.stderr.decode(errors='replace')[:240])
                result=json.loads(p.stdout)
                if isinstance(result,dict) and 'error' in result:raise ValueError(result['error'])
                if not result:raise ValueError('Fandt ingen understøttet rEFInd-installation. Kontrollér at EFI-partitionen er monteret på /boot/efi, /efi eller /boot.')
                GLib.idle_add(self.done,args[0],result,None)
            except Exception as e:GLib.idle_add(self.done,args[0],None,str(e))
        threading.Thread(target=work,daemon=True).start()
    def done(self,op,result,error):
        self.set_sensitive(True)
        if error:
            self.report="rEFInd Designer 2.1.0 · "+op+"\n"+error
            self.status.set_text('Handlingen blev afbrudt');self.message('Kunne ikke gennemføre',error)
        elif op=='scan':
            self.targets.remove_all();self.items=result
            for item in result:self.targets.append_text(item['path']+'/refind.conf')
            self.targets.set_active(0);self.status.set_text('Fundne EFI-grupper · '+str(len(self.current()['systems']))+'     Vælg dine ændringer')
        else:
            self.items[self.targets.get_active()]=result;self.selected()
            self.status.set_text('Gendannet' if op=='restore' else 'Gemt')
            self.message('Indstillingerne er gemt','Du kan se resultatet ved næste opstart.')
        return False
if __name__=='__main__':
    window=Window()
    Gtk.main()
