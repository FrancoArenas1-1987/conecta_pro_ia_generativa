"""Versioned organic publishing method. Offline assets, guarded sequence, read-only evaluation.

Only reviewed briefs + hash-approved service sources are used. No AI/network calls
occur during materialization. Existing campaign delivery journaling owns sending.
"""
from __future__ import annotations
from datetime import datetime,timezone,timedelta
from pathlib import Path
import hashlib,json,os,subprocess,wave
from PIL import Image,ImageDraw,ImageFont
from .service_images import read_registry,approved_paths,digest
from .publication_checks import FREE_SEARCH,DISCLAIMER,caption_digest,validate_caption
from .acquisition_tracking import tracking_code_for,tracked_whatsapp_url

STAGES=('need','guide','example','contact')
ROOT=Path(__file__).resolve().parents[2]

def load_method():
    path=Path(os.getenv('EDITORIAL_METHOD_CONFIG',str(ROOT/'config/editorial_method.json')))
    config=json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(config.get('enabled'),bool):raise ValueError('Editorial enabled flag must be boolean')
    return config

def editorial_root(settings):return Path(settings.output_root)/'instagram/editorial'

def next_editorial_item(db,manifest,now):
    """Called inside BEGIN IMMEDIATE. Never skip uncertain delivery or a missing step."""
    order=manifest.get('editorial_order') or []
    if not order or len(order)!=len(set(order)):raise ValueError('Invalid editorial sequence')
    entries={e['campaign_id']:e for e in manifest['entries']}
    last=db.execute('SELECT campaign,status FROM attempts ORDER BY started_at DESC,rowid DESC LIMIT 1').fetchone()
    if last:
        code,status=last
        if code not in order:raise ValueError('Sequence changed; reconcile history before switching version')
        if status in {'claimed','publishing','recovering','uncertain','partial'}:return None
        index=order.index(code)
        if status=='published':index=(index+1)%len(order)
        elif status!='failed':raise ValueError('Unknown editorial delivery state')
    else:index=0
    selected=entries.get(order[index])
    if selected is None:return None  # Unapproved/no supply/expired: never jump to another stage.
    previous=db.execute("SELECT started_at FROM attempts WHERE campaign=? AND status='published' ORDER BY started_at DESC LIMIT 1",(selected['campaign_id'],)).fetchone()
    if previous and now-datetime.fromisoformat(previous[0])<timedelta(days=float(manifest.get('repeat_after_days',7))):return None
    return selected


def _font(size,bold=True):
    candidates=[Path('C:/Windows/Fonts')/('segoeuib.ttf' if bold else 'segoeui.ttf'),Path('/usr/share/fonts/truetype/dejavu')/('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')]
    for p in candidates:
        if p.exists():return ImageFont.truetype(str(p),size)
    raise ValueError('Editorial font not installed')


def render_card(path,headline,body,*,label='CONECTAPROIA',page=None):
    """Reviewed native layout, exact copy, measured type. No edits to source photos."""
    im=Image.new('RGB',(1080,1350),'#143F34');draw=ImageDraw.Draw(im);boxes=[]
    def put(value,y,size=50,color='white',bold=True,height=240):
        for n in range(size,23,-1):
            f=_font(n,bold);b=draw.multiline_textbbox((90,y),value,font=f,spacing=14)
            if b[2]<=990 and b[3]<=min(y+height,1280):break
        else:raise ValueError('Editorial copy exceeds safe area')
        draw.multiline_text((90,y),value,font=f,fill=color,spacing=14);boxes.append([value,*b])
    offset=0
    put('ConectaProIA'+('   '+page if page else ''),80+offset,36,height=65)
    put(label,180+offset,27,'#D4EF79',height=55)
    put(headline,290+offset,78,height=250)
    put(body,590+offset,43,bold=False,height=220)
    draw.line((90,950+offset,990,950+offset),fill='#658576',width=2)
    put('WhatsApp +56 9 8343 4503',980+offset,36,height=60)
    put('conectaproia.cl',1040+offset,30,bold=False,height=50)
    put('Buscar contactos es gratis.',1100+offset,30,'#D4EF79',height=50)
    put('El servicio lo cobra cada profesional.',1160+offset,25,bold=False,height=50)
    im.save(path,quality=94)
    return boxes


def render_vertical(path,headline,body,*,label):
    im=Image.new('RGB',(1080,1920),'#143F34');d=ImageDraw.Draw(im);boxes=[]
    rows=[('ConectaProIA',300,36), (label,375,25),(headline,470,76),(body,730,40),('WhatsApp +56 9 8343 4503',1010,40),('conectaproia.cl',1090,31),('Buscar contactos es gratis.',1160,30),('El servicio lo cobra cada profesional.',1220,25)]
    for value,y,size in rows:
        for n in range(size,20,-1):
            f=_font(n);b=d.multiline_textbbox((90,y),value,font=f,spacing=12)
            if b[2]<=990 and b[3]<=min(y+(220 if y in [470,730] else 65),1300):break
        else:raise ValueError('Vertical editorial copy exceeds safe zone')
        d.multiline_text((90,y),value,font=f,fill='#D4EF79' if y in [375,1160] else 'white',spacing=12);boxes.append([value,*b])
    im.save(path,quality=94);return boxes


def render_video(folder,brief):
    import imageio_ffmpeg
    import numpy as np
    headings=[brief['headline'],'Tu necesidad\n+ tu comuna','Ejemplo de\nprimer mensaje','Consulta opciones.\nTú decides.']
    bodies=['Busca contactos según tu comuna.','Cuéntanos qué necesitas resolver.',brief['example'],'Confirma valor y disponibilidad\ncon cada profesional.']
    paths=[];boxes=[]
    for i,(h,b) in enumerate(zip(headings,bodies)):
        p=folder/f'scene_{i}.jpg';boxes+=render_vertical(p,h,b,label='EJEMPLO ILUSTRATIVO · NO ES UN CHAT REAL');paths.append(p)
    audio=folder/'audio.wav';sr=24000;t=np.arange(sr*12)/sr
    envelope=np.minimum(1,t/.4)*np.minimum(1,(12-t)/.5)
    sound=(.035*np.sin(2*np.pi*220*t)+.025*np.sin(2*np.pi*330*t))*envelope
    with wave.open(str(audio),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(sr);w.writeframes((sound*32767).astype('<i2').tobytes())
    # Offline motion: gentle zoom on four native text cards, audio synthesized here.
    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-y','-v','error']
    for p in paths:cmd+=['-loop','1','-t','3','-i',str(p)]
    cmd+=['-i',str(audio)]
    filters=[f'[{i}:v]scale=1080:1920,zoompan=z=1.0+0.00008*on:x=iw/2-iw/zoom/2:y=ih/2-ih/zoom/2:d=1:s=1080x1920:fps=24,trim=duration=3,setpts=PTS-STARTPTS[v{i}]' for i in range(4)]
    filters+=['[v0][v1][v2][v3]concat=n=4:v=1:a=0[v]']
    video=folder/'example.mp4';cmd+=['-filter_complex',';'.join(filters),'-map','[v]','-map','4:a','-t','12','-c:v','libx264','-preset','veryfast','-threads','2','-c:a','aac','-pix_fmt','yuv420p','-movflags','+faststart',str(video)]
    subprocess.run(cmd,check=True,capture_output=True,timeout=240)
    return video,paths[0],boxes


def _materialize(settings,config):
    from .campaign_queue import atomic_json
    from .publication_checks import phone_from_url
    if phone_from_url(settings.instagram_whatsapp_client_url)!='56983434503':raise ValueError('Review native template contact before changing the WhatsApp account')
    root=editorial_root(settings);registry=read_registry(Path(settings.output_root)/'instagram/catalog/service_images.json')
    sources=approved_paths(registry,Path(settings.instagram_publish_assets_root))
    fingerprint=hashlib.sha256(json.dumps({k:v for k,v in config.items() if k!="enabled"},sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:12]
    path=root/'manifest.json'
    if path.exists():
        old=json.loads(path.read_text(encoding='utf-8'))
        if old.get('config_hash')!=fingerprint:raise ValueError('Editorial configuration changed; reconcile the plan explicitly')
        # Hashes are checked again by the delivery engine before any external call.
        for code,expected in old['source_sha256'].items():
            if code not in sources or digest(sources[code])!=expected:raise ValueError('Editorial source approval changed: '+code)
        old['enabled']=config['enabled']
        atomic_json(path,old)
        sync_public_assets(settings,old)
        return old
    root.mkdir(parents=True,exist_ok=True);entries=[];layouts=[]
    base=str(config.get('public_base_url') or settings.instagram_public_base_url or '').rstrip('/')
    if not base.startswith('https://'):raise ValueError('Editorial publishing requires an HTTPS public base URL')
    version=config['method_version']
    codes=config['focus_services']
    if not codes or len(codes)!=len(set(codes)):raise ValueError('Focus services must be unique and nonempty')
    for code in codes:
        if code not in sources or code not in config['briefs']:raise ValueError('Reviewed source/brief missing: '+code)
        brief=config['briefs'][code];folder=root/(code+'_'+fingerprint);folder.mkdir(exist_ok=True)
        relative=lambda p:p.relative_to(root).as_posix()
        url=lambda p:base+'/'+digest(p)+p.suffix
        for stage in STAGES:
            campaign_id='ed_'+code+'_'+stage+'_'+fingerprint
            ref=tracking_code_for('campaign:'+campaign_id)
            cta='Cuéntanos qué necesitas y en qué comuna buscas atención.'
            introduction={'need':brief['headline'].replace('\n',' ')+' ConectaProIA te ayuda a buscar contactos.', 'guide':'Prepara tu consulta: qué necesitas, tu comuna y los detalles que ayuden a explicar tu búsqueda. '+brief['detail'].replace('\n',' '), 'example':'Ejemplo ilustrativo de primer mensaje; no es una conversación real ni una respuesta del servicio. '+brief['example'].replace('\n',' '),'contact':'Tu necesidad y tu comuna: dos datos para empezar a buscar contactos de '+brief['name'].lower()+'.'}[stage]
            caption=introduction+'\n\n'+FREE_SEARCH+'\n\n'+cta+'\nWhatsApp: '+tracked_whatsapp_url(settings.instagram_whatsapp_client_url,ref,brief['name'])+'\nWeb: https://conectaproia.cl\n\n'+DISCLAIMER+'\n\n#ConectaProIA #ServiciosChile'
            validate_caption(caption,whatsapp_url=settings.instagram_whatsapp_client_url)
            e={'campaign_id':campaign_id,'title':brief['name']+' · '+stage,'enabled':True,'approval_status':'approved','approval_source':'reviewed_native_template_and_brief','availability_scope':'specific','required_service_codes':[code],'objective':'captar_clientes','caption':caption,'caption_sha256':caption_digest(caption),'tracking_code':ref,'publish_stories':False,'editorial':{'method_version':version,'plan_id':fingerprint,'sequence_id':code+'_'+fingerprint,'service_code':code,'stage':stage,'purpose':{'need':'recognize_need','guide':'prepare_enquiry','example':'explain_first_message','contact':'invite_enquiry'}[stage]}}
            if stage=='need':
                p=folder/'need.jpg'
                if brief.get('need_image'):
                    import shutil
                    source=(ROOT/brief['need_image']).resolve()
                    if not source.is_relative_to((ROOT/'assets').resolve()) or digest(source)!=brief.get('need_image_sha256'):raise ValueError('Editorial approved visual changed')
                    shutil.copyfile(source,p)
                else:
                    layouts+=render_card(p,brief['headline'],'Cuéntanos qué necesitas\ny en qué comuna.',label=brief['name'].upper())
                e.update(media_type='image',image=relative(p),sha256=digest(p),public_image_url=url(p))
            elif stage=='guide':
                slides=[]
                copy=[('Antes de consultar…','Prepara estos datos para\nexplicar tu necesidad.'),('¿Qué necesitas?',brief['detail']),('¿En qué comuna?','Indica dónde buscas atención.\nLa cobertura se confirma\ncon cada profesional.'),('Antes de contratar','Pregunta por valor, alcance\ny disponibilidad.')]
                for i,(h,b) in enumerate(copy):
                    p=folder/f'guide_{i+1}.jpg';layouts+=render_card(p,h,b,label=brief['name'].upper(),page=f'{i+1}/4');slides.append(p)
                e.update(media_type='carousel',images=[relative(p) for p in slides],image_sha256=[digest(p) for p in slides],public_image_urls=[url(p) for p in slides])
            elif stage=='example':
                p,cover,boxes=render_video(folder,brief);layouts+=boxes
                e.update(media_type='video',video=relative(p),sha256=digest(p),cover=relative(cover),cover_sha256=digest(cover),duration_seconds=12,public_video_url=url(p),audio='original_locally_synthesized')
            else:
                p=folder/'contact.jpg';layouts+=render_vertical(p,'Tu necesidad.\nTu comuna.','Busca contactos de\n'+brief['name'].lower()+'.',label='EMPIEZA POR WHATSAPP')
                e.update(media_type='story',story_image=relative(p),story_sha256=digest(p),public_story_image_url=url(p))
            entries.append(e)
    manifest={'created_at':datetime.now(timezone.utc).isoformat(),'schema_version':2,'enabled':config['enabled'],'editorial_method':version,'config_hash':fingerprint,'source_sha256':{c:digest(sources[c]) for c in codes},'min_interval_hours':max(float(config.get('min_interval_hours',4)),float(settings.instagram_post_interval_minutes)/60),'repeat_after_days':config.get('repeat_after_days',7),'editorial_order':[e['campaign_id'] for e in entries],'entries':entries}
    atomic_json(root/'layout.json',{'safe_zones_checked':True,'boxes':layouts});atomic_json(path,manifest)
    sync_public_assets(settings,manifest)
    return manifest




def materialize(settings,config):
    root=editorial_root(settings);root.mkdir(parents=True,exist_ok=True)
    lock=root/'plan.build.lock'
    try:fd=os.open(str(lock),os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:raise ValueError('Editorial preparation already running; inspect lock before retrying') from None
    try:
        with os.fdopen(fd,'w') as stream:stream.write(str(os.getpid()))
        return _materialize(settings,config)
    finally:lock.unlink(missing_ok=True)


def sync_public_assets(settings,manifest):
    """Expose only checksum-approved JPEG/MP4 bytes, never captions, queues or analytics."""
    import shutil
    root=editorial_root(settings)
    destination=os.getenv('EDITORIAL_PUBLIC_ASSETS_ROOT')
    if not destination:raise ValueError('EDITORIAL_PUBLIC_ASSETS_ROOT must point to the public media directory')
    destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
    for e in manifest['entries']:
        files=[(e[k],e[h]) for k,h in [('image','sha256'),('story_image','story_sha256'),('video','sha256'),('cover','cover_sha256')] if e.get(k)]
        files+=list(zip(e.get('images',[]),e.get('image_sha256',[])))
        for relative,expected in files:
            source=(root/relative).resolve()
            if not source.is_relative_to(root.resolve()) or source.suffix not in {'.jpg','.mp4'} or digest(source)!=expected:raise ValueError('Unapproved editorial public asset')
            target=destination/(expected+source.suffix)
            if target.exists():
                if digest(target)!=expected:raise ValueError('Public editorial asset changed')
            else:
                temp=destination/(expected+'.tmp')
                shutil.copyfile(source,temp);os.replace(temp,target)


def run_editorial_slot(service,*,now=None):
    from .campaign_queue import run_campaign_slot
    config=load_method()
    if not config['enabled']:raise ValueError('Editorial method is disabled')
    materialize(service.settings,config)
    result=run_campaign_slot(service,now=now,root=editorial_root(service.settings))
    return result or {'skipped':True,'reason':'editorial_sequence_waiting','publication':{'status':'skipped'}}


def refresh_method_report(settings,*,now=None):
    """Report from stored snapshots only. No API reads, no decisions that publish."""
    import statistics
    from .campaign_queue import atomic_json
    from .social_analytics import parse_time,publication_index
    import sqlite3
    now=now or datetime.now(timezone.utc)
    folder=Path(settings.output_root)/'instagram/analytics';records=[]
    path=folder/'observations.sqlite3'
    if path.exists():
        with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as db:
            records=[json.loads(r[0]) for r in db.execute('SELECT record FROM observations')]
    by_id,_=publication_index(settings.output_root)
    selected={}
    for r in records:
        meta=by_id.get((r.get('platform'),str(r.get('media_id'))),{})
        if meta.get('editorial'):r={**r,'editorial':meta['editorial'],'tracking_code':meta.get('tracking_code')}
        published=parse_time(r.get('timestamp'));collected=parse_time(r.get('collected_at'))
        if not published or not collected:continue
        lower,upper=(12,24) if r.get('format')=='story' else (48,96)
        age=(collected-published).total_seconds()/3600
        if not lower<=age<=upper or collected>now:continue
        key=(r.get('platform'),r.get('media_id'))
        if key not in selected or collected>parse_time(selected[key]['collected_at']):selected[key]=r
    groups={}
    for r in selected.values():
        e=r.get('editorial') or {};key=(e.get('method_version','legacy'),e.get('service_code') or r.get('category_id','unknown'),e.get('stage','legacy'),r.get('platform'),r.get('format'))
        g=groups.setdefault(key,[]);g.append(r)
    try:attribution=json.loads((folder/'latest.json').read_text(encoding='utf-8')).get('whatsapp_attribution',{})
    except (FileNotFoundError,ValueError):attribution={}
    rows=[]
    config=load_method()
    for key,items in sorted(groups.items(),key=lambda item:str(item[0])):
        reaches=[x['metrics']['reach'] for x in items if isinstance((x.get('metrics') or {}).get('reach'),(int,float))]
        refs=sorted({x['tracking_code'] for x in items if x.get('tracking_code')})
        counts={ref:(attribution.get('per_reference') or {}).get(ref) for ref in refs}
        enough=len(reaches)>=config.get('minimum_comparable_posts',6) and sum(reaches)>=config.get('minimum_summed_reach',200)
        rows.append(dict(zip(['method_version','service_code','stage','platform','format'],key),posts=len(items),posts_with_reach=len(reaches),median_reach=statistics.median(reaches) if reaches else None,summed_post_reach=sum(reaches) if reaches else None,consultations_per_reference=counts,evidence_status='sample_threshold_met_requires_comparable_group' if enough else 'insufficient_data'))
    root=editorial_root(settings);plan_path=root/'manifest.json';progress={}
    if plan_path.exists():
        plan=json.loads(plan_path.read_text(encoding='utf-8'));progress['plan_id']=plan['config_hash']
        queue_path=root/'queue.sqlite3'
        if queue_path.exists():
            with sqlite3.connect(queue_path.resolve().as_uri()+'?mode=ro',uri=True) as db:
                attempts=db.execute('SELECT campaign,started_at,status FROM attempts ORDER BY started_at DESC,rowid DESC').fetchall()
            progress.update(attempts=len(attempts),published=sum(a[2]=='published' for a in attempts),last_attempt=dict(zip(['campaign_id','started_at','status'],attempts[0])) if attempts else None)
            starts=[parse_time(a[1]) for a in attempts if a[2]=='published']
            if starts:
                start=min(starts);end=start+timedelta(days=28)
                progress.update(observation_starts_at=start.isoformat(),observation_ends_at=end.isoformat(),phase='observing' if now<end else 'review_due')
    report={'generated_at':now.isoformat(),'method_enabled':config['enabled'],'progress':progress,'groups':rows,'attribution_status':attribution.get('status','unavailable'),'automatic_frequency_changes':False,'limitations':['Matched observation ages: 48-96h for Feed/Reels/carousels; 12-24h for Stories.','Different stages/formats/services are not directly comparable.','References are shared across channels and repetitions; counts must not be summed as unique customers.','Missing metrics remain unknown. No attributed enquiries is not no enquiries.','Summed post reach is not unique people. Enquiries do not demonstrate contracts.','No winner or frequency increase is selected automatically.']}
    atomic_json(folder/'editorial_method.json',report)
    import html
    cells=''.join('<tr>'+''.join('<td>'+html.escape(str(r.get(k)))+'</td>' for k in ['method_version','service_code','stage','platform','format','posts','median_reach','evidence_status'])+'</tr>' for r in rows)
    document='<!doctype html><html lang="es"><meta charset="utf-8"><title>Seguimiento del método editorial</title><style>body{font:16px system-ui;margin:30px;color:#143f34}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:10px}small{display:block}</style><h1>Seguimiento del método editorial</h1><p>Solo diagnóstico. No modifica frecuencia ni publica.</p><p>Actualizado: '+html.escape(report['generated_at'])+'</p><p>Atribución: '+html.escape(report['attribution_status'])+'</p><table><thead><tr>'+''.join('<th>'+k+'</th>' for k in ['Método','Servicio','Etapa','Red','Formato','Posts','Mediana alcance','Evidencia'])+'</tr></thead><tbody>'+cells+'</tbody></table><ul>'+''.join('<li>'+html.escape(x)+'</li>' for x in report['limitations'])+'</ul></html>'
    (folder/'editorial_method.html').write_text(document,encoding='utf-8')
    return report
