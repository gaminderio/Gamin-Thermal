import os, socket, fcntl, sys, time, math, struct, zlib, base64, json, tempfile
from pathlib import Path
class Instance:
    def __init__(self):
        base=Path(os.environ.get('XDG_RUNTIME_DIR',str(Path.home()/'.cache')))/'gamin-thermal'
        base.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.path=base/'dashboard.sock'; self.lock=open(base/'dashboard.lock','a')
        try: fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            import time
            for _ in range(20):
                try:
                    with socket.socket(socket.AF_UNIX) as s: s.connect(str(self.path)); s.sendall(b'show')
                    sys.exit(0)
                except OSError: time.sleep(.1)
            sys.exit('Gamín Thermal is already running; could not contact it.')
        self.path.unlink(missing_ok=True); self.server=socket.socket(socket.AF_UNIX); self.server.bind(str(self.path)); self.server.listen(4); self.server.setblocking(False)
    def poll(self,show):
        try:
            conn,_=self.server.accept(); conn.close(); show()
        except BlockingIOError: pass
    def close(self):
        self.server.close(); self.path.unlink(missing_ok=True); self.lock.close()
def temperature_badge(value, limit):
    # Invalid/missing samples must never look like a cold CPU.
    if value is None or not math.isfinite(value) or not 0 < value <= 125:
        return '--', '#bac2c7', None
    threshold = limit if limit is not None and 65 <= limit <= 100 else 95
    color = '#ff8575' if value >= threshold else '#ffcd72' if value >= threshold-7 else '#b6e985'
    return str(int(value+0.5)), color, value

# A small high-contrast bitmap font; no external font or image dependencies.
DIGITS = {
    '0': ('01110','11011','11011','11011','11011','11011','01110'),
    '1': ('00100','01100','00100','00100','00100','00100','01110'),
    '2': ('01110','11011','00011','00110','01100','11000','11111'),
    '3': ('11110','00011','00011','01110','00011','00011','11110'),
    '4': ('11011','11011','11011','11111','00011','00011','00011'),
    '5': ('11111','11000','11000','11110','00011','11011','01110'),
    '6': ('01110','11000','11000','11110','11011','11011','01110'),
    '7': ('11111','00011','00110','00110','01100','01100','01100'),
    '8': ('01110','11011','11011','01110','11011','11011','01110'),
    '9': ('01110','11011','11011','01111','00011','00011','01110'),
    '-': ('00000','00000','00000','01110','01110','00000','00000'),
}
def badge_png(label, color, size=32):
    # Render an RGBA PNG in pure Python, shared by Tk and GTK. The small
    # degree mark sits above the digits, without reducing their width.
    size=max(16,min(128,int(size)))
    fg=tuple(bytes.fromhex(color.lstrip('#')))+(255,)
    bg=(30,35,39,255); border=(80,91,99,255)
    pixels=bytearray(bg*(size*size))
    def pixel(x,y,c):
        if 0<=x<size and 0<=y<size:
            i=(y*size+x)*4; pixels[i:i+4]=bytes(c)
    # Subtle border, transparent rounded corners.
    r=max(2,size//7)
    for y in range(size):
        for x in range(size):
            dx=max(r-x,0,x-(size-1-r)); dy=max(r-y,0,y-(size-1-r))
            if dx*dx+dy*dy>r*r: pixel(x,y,(0,0,0,0))
            elif x==0 or y==0 or x==size-1 or y==size-1: pixel(x,y,border)
    chars=[DIGITS.get(c,DIGITS['-']) for c in label[:3]]
    cols=6*len(chars)-1
    # Fractional cell scaling makes digits fill the icon at 16, 24, 32 ... px.
    scale=min((size-4)/cols,(size-5)/7)
    width=max(1,round(cols*scale)); height=max(1,round(7*scale))
    x0=(size-width)//2; y0=max(2,(size-height)//2+1)
    for y in range(height):
        gy=min(6,int(y*7/height))
        for x in range(width):
            gx=min(cols-1,int(x*cols/width)); ci, cx=divmod(gx,6)
            if cx<5 and chars[ci][gy][cx]=='1': pixel(x0+x,y0+y,fg)
    if label!='--' and size>=24 and y0>=5:
        # Only add a degree mark when there is room, prioritizing the number.
        d=max(1,size//24); x0d=size-3*d-2; y0d=2
        for dy in range(3*d):
            for dx in range(3*d):
                if (dx//d,dy//d) in ((1,0),(0,1),(2,1),(1,2)): pixel(x0d+dx,y0d+dy,fg)
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    raw=b''.join(b'\0'+pixels[y*size*4:(y+1)*size*4] for y in range(size))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,6,0,0,0))
            +chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''))

class Tray:
    def __init__(self,root,icon,show,quit_ui,tr,read_temperature=None,read_limit=None,read_bypass=None,preview=None):
        self.root=root; self.show=show; self.quit_ui=quit_ui; self.tr=tr; self.icon=None
        self.gear=str(icon); self.read_temperature=read_temperature; self.read_limit=read_limit; self.read_bypass=read_bypass
        self.next_sample=0.0; self.badge_key=None; self.badge_active=False; self.render_error=False
        self.preview=preview; self.preview_path=Path.home()/'.config/gamin-thermal/tray-preview.json'
        try: self.preview_scale=float(json.loads(self.preview_path.read_text()).get('scale',1)); assert self.preview_scale in (.75,1,1.25,1.5)
        except (OSError,ValueError,TypeError,AssertionError,AttributeError): self.preview_scale=1.
        self.preview_box=None; self.preview_rows={}; self.preview_signature=None; self.preview_title=None
        self.window_key=None; self.window_images=[]; self.window_error=False
        try:
            import gi
            gi.require_version('Gtk','3.0')
            from gi.repository import Gtk,GLib,GdkPixbuf
            self.Gtk=Gtk; self.GLib=GLib; self.GdkPixbuf=GdkPixbuf
            ok,_=Gtk.init_check([])
            if not ok: return
            self.icon=Gtk.StatusIcon.new_from_file(str(icon)); self.icon.set_visible(True); self.icon.set_tooltip_text('Gamín Thermal Controller')
            self.icon.connect('activate',lambda *_:root.after(0,show))
            self.icon.connect('popup-menu',self.popup)
            self.icon.set_has_tooltip(True)
            self.icon.connect('query-tooltip',self.query_tooltip)
        except Exception as e: print('Tray:',e,file=sys.stderr)
    def preview_data(self):
        try:return self.preview() if self.preview else None
        except Exception:return None
    def refresh_preview(self,data):
        specs,samples=data; Gtk=self.Gtk
        signature=(tuple(specs),self.preview_scale)
        if self.preview_box is None or self.preview_signature!=signature:
            box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=max(2,round(4*self.preview_scale))); box.set_border_width(round(6*self.preview_scale))
            self.preview_title=Gtk.Label(); self.preview_title.set_xalign(0); box.pack_start(self.preview_title,False,False,0)
            self.preview_rows={}
            for k in specs:
                line=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=6)
                name=Gtk.Label(); name.set_xalign(0); name.set_width_chars(12)
                bar=Gtk.ProgressBar(); bar.set_size_request(round(76*self.preview_scale),max(6,round(9*self.preview_scale)))
                value=Gtk.Label(); value.set_width_chars(9); value.set_xalign(1)
                line.pack_start(name,False,False,0); line.pack_start(bar,True,True,0); line.pack_start(value,False,False,0)
                box.pack_start(line,False,False,0); self.preview_rows[k]=(name,bar,value)
            # Scale the label font as well as the bars.
            try:
                from gi.repository import Pango
                desc=Pango.FontDescription(f'Sans {max(7,round(9*self.preview_scale))}')
                self.preview_title.override_font(desc)
                for name,_,value in self.preview_rows.values(): name.override_font(desc); value.override_font(desc)
            except Exception: pass
            self.preview_box=box; self.preview_signature=signature; box.show_all()
        self.preview_title.set_text('GAMÍN THERMAL'+(' · BYPASS' if self.read_bypass and self.read_bypass() else ''))
        for k,(name,bar,value) in self.preview_rows.items():
            title,unit,color=specs[k]; n,limit=samples.get(k,(None,95))
            valid=isinstance(n,(int,float)) and math.isfinite(n) and n>=0 and (unit!='°C' or 0<n<=150) and (unit!='%' or n<=100)
            name.set_text(self.tr(title)); value.set_text(f'{n:.0f}{unit}' if valid else 'N/D')
            bar.set_fraction(max(0.,min(1.,n/(limit if unit.strip()=='RPM' and limit>0 else 100))) if valid else 0.)
    def query_tooltip(self,icon,x,y,keyboard,tooltip):
        data=self.preview_data()
        if data is None:
            tooltip.set_text(getattr(self,'tooltip_text','Gamín Thermal Controller')); return True
        try:
            self.refresh_preview(data); tooltip.set_custom(self.preview_box); return True
        except Exception:
            tooltip.set_text(getattr(self,'tooltip_text','Gamín Thermal Controller')); return True
    def set_preview_scale(self,scale):
        self.preview_scale=scale; self.preview_signature=None
        try:
            self.preview_path.parent.mkdir(parents=True,exist_ok=True)
            fd,name=tempfile.mkstemp(dir=self.preview_path.parent)
            try:
                with os.fdopen(fd,'w') as f: json.dump({'scale':scale},f)
                os.replace(name,self.preview_path)
            finally:
                if os.path.exists(name): os.unlink(name)
        except OSError: pass
    def popup(self,icon,button,when):
        m=self.Gtk.Menu()
        for label,fn in [('Abrir programa',self.show),('Salir del programa',self.quit_ui)]:
            item=self.Gtk.MenuItem(label=self.tr(label)); item.connect('activate',lambda _,f=fn:self.root.after(0,f)); m.append(item)
        size=self.Gtk.MenuItem(label=self.tr('Tamaño de vista previa')); sub=self.Gtk.Menu()
        for scale in (.75,1,1.25,1.5):
            item=self.Gtk.MenuItem(label=('✓ ' if scale==self.preview_scale else '')+f'{scale*100:.0f} %'); item.connect('activate',lambda _,v=scale:self.set_preview_scale(v)); sub.append(item)
        size.set_submenu(sub); m.append(size)
        m.show_all(); self.menu=m
        m.popup(None,None,self.Gtk.StatusIcon.position_menu,icon,button,when)
    def available(self):
        return bool(self.icon is not None and self.icon.is_embedded())
    def update_temperature(self):
        # Tk window icon is independent of the tray, so it also works when
        # Gtk or the notification area is unavailable.
        if self.read_temperature is None: return
        now=time.monotonic()
        if now < self.next_sample: return
        self.next_sample=now+2.0
        try: value=float(self.read_temperature())
        except Exception: value=None
        try: limit=float(self.read_limit()) if self.read_limit else None
        except Exception: limit=None
        label,color,value=temperature_badge(value,limit)
        key=(label,color)
        if key!=self.window_key:
            try:
                import tkinter as tk
                images=[tk.PhotoImage(master=self.root,data=base64.b64encode(badge_png(label,color,s)),format='png') for s in (16,24,32,48,64)]
                self.root.iconphoto(False,*images)
                self.window_images=images; self.window_key=key
            except Exception as e:
                if not self.window_error:
                    print('Taskbar temperature badge:',e,file=sys.stderr); self.window_error=True
        if self.icon is None: return
        self.tooltip_text='Gamín Thermal Controller'+(' · BYPASS' if self.read_bypass and self.read_bypass() else '')+'\nCPU: '+(f'{value:.1f} °C' if value is not None else 'N/A')
        data=self.preview_data()
        if data is not None and self.preview_box is not None:
            try:self.refresh_preview(data)
            except Exception:pass
        size=max(16,min(64,int(self.icon.get_size() or 24)))
        tray_key=(label,color,size)
        if self.badge_active and tray_key==self.badge_key: return
        try:
            loader=self.GdkPixbuf.PixbufLoader.new_with_type('png')
            loader.write(badge_png(label,color,size)); loader.close()
            pix=loader.get_pixbuf()
            if pix is None: raise RuntimeError('PNG icon unavailable')
            self.icon.set_from_pixbuf(pix)
            self.badge_active=True; self.badge_key=tray_key
        except Exception as e:
            if self.badge_active: self.icon.set_from_file(self.gear)
            self.badge_active=False; self.badge_key=None
            if not self.render_error:
                print('Tray temperature badge:',e,file=sys.stderr); self.render_error=True
    def pump(self):
        if self.icon is not None:
            ctx=self.GLib.MainContext.default()
            for _ in range(15):
                if not ctx.pending(): break
                ctx.iteration(False)
        self.update_temperature()
    def close(self):
        if self.icon is not None: self.icon.set_visible(False)

