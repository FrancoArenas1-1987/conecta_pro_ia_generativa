"""Build a local, disabled gasfiteria campaign review package. No network or publishing."""
from pathlib import Path
import hashlib,json,sys,html
from PIL import Image,ImageDraw,ImageFont
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from conecta_video_ai.acquisition_tracking import tracking_code_for,tracked_whatsapp_url
from conecta_video_ai.publication_checks import FREE_SEARCH,DISCLAIMER,validate_caption,caption_digest
from create_motion_reels import Renderer,original_audio
from moviepy.editor import VideoClip,AudioFileClip
from prepare_contact_ads import delivery
OUT=ROOT/'output/advertising/piloto_gasfiteria_2026_12_02'
OUT.mkdir(parents=True,exist_ok=True)
for kind in ['feed','story']:
 source=OUT/f'gasfiteria_{kind}_original.png'
 if not source.exists():raise FileNotFoundError(source)
 delivery(source,OUT/f'gasfiteria_{kind}.jpg',story=kind=='story',background='143F34',native_story=kind=='story')
BG='#143F34';INK='#FFFFFF';ACC='#D4EF79'
boxes=[]
def font(n,bold=True):return ImageFont.truetype('C:/Windows/Fonts/'+('segoeuib.ttf' if bold else 'segoeui.ttf'),n)
def text(im,value,x,y,size=48,color=INK,maxw=888,bold=True):
 d=ImageDraw.Draw(im);f=font(size,bold);b=d.multiline_textbbox((x,y),value,font=f,spacing=14)
 if b[2]>x+maxw or b[3]>im.height-75:raise ValueError('Copy out of bounds: '+value)
 d.multiline_text((x,y),value,font=f,fill=color,spacing=14)
 boxes.append({'file':current,'text':value,'box':list(b)})
def base(story=False):
 im=Image.new('RGB',(1080,1920 if story else 1350),BG)
 return im
def brand(im,num=None,story=False):
 text(im,'ConectaProIA',88,290 if story else 82,36)
 if num:text(im,num,870,82,28,color=ACC,maxw=130)
def footer(im,story=False):
 y=1080 if story else 1055;d=ImageDraw.Draw(im)
 d.line((88,y-28,992,y-28),fill='#5A7B6F',width=2)
 text(im,'WhatsApp +56 9 8343 4503',88,y,39)
 text(im,'conectaproia.cl',88,y+60,31,bold=False)
 text(im,'Buscar contactos es gratis.',88,y+116,30,color=ACC)
 text(im,'El servicio lo cobra cada profesional.',88,y+165,26,bold=False)
slides=[('Antes de pedir\nun gasfíter…','Tres datos para explicar\nmejor lo que necesitas.','Guarda esta guía para tu próxima consulta.'),('¿Qué ocurre?','Describe lo que observas.\nPor ejemplo: la llave gotea.','No necesitas hacer un diagnóstico.'),('¿Dónde y desde cuándo?','Indica tu comuna y cuenta\ncuándo comenzó el problema.','Comparte una foto si te la solicitan.'),('Empieza con\nun mensaje.','“Busco contactos de gasfitería.\nMi comuna es…”','Confirma valor, alcance y disponibilidad\ndirectamente con cada profesional.')]
files=[]
for i,(title,body,detail) in enumerate(slides,1):
 current=f'carrusel_{i:02}.jpg';im=base();brand(im,f'{i:02}/04');text(im,'GASFITERÍA · GUÍA DE CONSULTA',88,190,28,color=ACC)
 text(im,title,88,280,76);text(im,body,88,535,47,bold=False)
 ImageDraw.Draw(im).rounded_rectangle((88,760,992,940),radius=24,fill='#244F40')
 text(im,detail,116,798,31,maxw=850,bold=False);footer(im);im.save(OUT/current,quality=95);files.append(current)
current='story_recordatorio.jpg';im=base(True);brand(im,story=True);text(im,'¿Buscas\nun gasfíter?',88,410,89)
text(im,'Empieza con dos datos:',88,660,44,bold=False);text(im,'Tu necesidad.\nTu comuna.',88,755,66,color=ACC);footer(im,True);im.save(OUT/current,quality=95)
(OUT/'layout_checks.json').write_text(json.dumps({'text_bounds_checked':True,'story_core_bottom':1300,'boxes':boxes},ensure_ascii=False,indent=2),encoding='utf-8')
# A demonstration of the first message; this does not impersonate a live conversation.
spec={'id':'gasfiteria_mensaje_20261202_v1','style':'animated_message','duration':15,'palette':[BG,INK,ACC],'eyebrow':'EJEMPLO DE PRIMER MENSAJE','headlines':['¿Buscas\nun gasfíter?','Tu necesidad\n+ tu comuna','Consulta opciones.\nTú decides.','Empieza con\nun mensaje.'],'body':['Busca contactos de gasfitería.','Ejemplo de consulta; no es un chat real.','Confirma valor y disponibilidad.','Escríbenos por WhatsApp.'],'phases':[0,2.3,7.5,10.5,15]}
(OUT/'reel.spec.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf-8')
r=Renderer(spec,OUT)
for i,t in enumerate([1,4,8.5,12],1):Image.fromarray(r.frame(t)).save(OUT/f'reel_escena_{i}.jpg',quality=93)
Image.fromarray(r.frame(1)).save(OUT/'reel_portada.jpg',quality=95)
if '--skip-video' not in sys.argv:
 wav=OUT/'reel_audio_original.wav';original_audio(wav,15,20261202)
 audio=AudioFileClip(str(wav));clip=VideoClip(r.frame,duration=15).set_audio(audio)
 clip.write_videofile(str(OUT/'reel_primer_mensaje.mp4'),fps=24,codec='libx264',audio_codec='aac',audio_bitrate='160k',preset='veryfast',threads=4,temp_audiofile=str(OUT/'reel_temp.m4a'),remove_temp=True,logger=None,ffmpeg_params=['-pix_fmt','yuv420p','-movflags','+faststart'])
 clip.close();audio.close()
 print('REEL RENDERED',flush=True)
(OUT/'reel_layout.json').write_text(json.dumps({'safe_rectangle':[90,290,990,1240],'boxes':[list(b) for b in sorted(r.boxes)]},ensure_ascii=False,indent=2),encoding='utf-8')
def sha(p):return hashlib.sha256((OUT/p).read_bytes()).hexdigest()
entries=[]
def entry(code,title,kind,intro,cta,**media):
 ref=tracking_code_for('campaign:'+code);url=tracked_whatsapp_url('https://wa.me/56983434503',ref,'gasfitería')
 caption=intro+'\n\n'+FREE_SEARCH+'\n\n'+cta+'\nWhatsApp: '+url+'\nWeb: https://conectaproia.cl\n\n'+DISCLAIMER+'\n\n#ConectaProIA #Gasfitería #ServiciosChile'
 validate_caption(caption,whatsapp_url='https://wa.me/56983434503')
 e=dict(campaign_id=code,title=title,objective='captar_clientes',availability_scope='specific',required_service_codes=['gasfiteria'],media_type=kind,caption=caption,caption_sha256=caption_digest(caption),tracking_code=ref,approval_status='pending_review',enabled=False,repeat_after_days=21,**media)
 (OUT/(code+'_caption.txt')).write_text(caption,encoding='utf-8');entries.append(e)
entry('gasfiteria_gotera_20261202_v1','Esa gotera sigue pendiente','image','¿Esa gotera sigue pendiente? ConectaProIA te ayuda a buscar contactos de gasfitería según tu comuna.','Cuéntanos qué necesitas y en qué comuna buscas atención.',image='gasfiteria_feed.jpg',story_image='gasfiteria_story.jpg',publish_stories=True)
entry('gasfiteria_guia_20261202_v1','Antes de pedir un gasfíter','carousel','Antes de pedir un gasfíter, prepara tres datos: qué ocurre, en qué comuna necesitas atención y desde cuándo observas el problema. No necesitas diagnosticar la falla.','Guarda esta guía. Si buscas contactos, cuéntanos tu necesidad y comuna.',images=files,publish_stories=False,integration_status='requires_editorial_carousel_adapter')
entry('gasfiteria_mensaje_20261202_v1','Así empieza una consulta de gasfitería','video','¿No sabes qué escribir? Este video muestra un ejemplo de primer mensaje: busco contactos de gasfitería y mi comuna es… Es una demostración, no una conversación real ni una promesa de disponibilidad.','Escríbenos qué necesitas y tu comuna.',video='reel_primer_mensaje.mp4',cover='reel_portada.jpg',duration_seconds=15,publish_stories=False)
entry('gasfiteria_recordatorio_20261202_v1','Tu necesidad y tu comuna','story','¿Buscas contactos de gasfitería? Empieza por contarnos tu necesidad y la comuna donde buscas atención.','Consulta disponibilidad y condiciones con cada profesional.',story_image='story_recordatorio.jpg',integration_status='story_only_requires_explicit_channel_selection')
for e in entries:
 for k,h in [('image','sha256'),('story_image','story_sha256'),('video','sha256'),('cover','cover_sha256')]:
  if e.get(k) and (OUT/e[k]).exists():e[h]=sha(e[k])
 if e.get('images'):e['image_sha256']=[sha(f) for f in e['images']]
(OUT/'manifest.review.json').write_text(json.dumps({'schema_version':2,'enabled':False,'status':'local_review_only','min_interval_hours':24,'repeat_after_days':21,'entries':entries},ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'editorial_sequence.json').write_text(json.dumps({'scheduled':False,'timezone':'America/Santiago','steps':[{'day':'Lunes','piece':entries[0]['campaign_id'],'purpose':'Reconocer la necesidad'},{'day':'Miércoles','piece':entries[1]['campaign_id'],'purpose':'Preparar la consulta'},{'day':'Viernes','piece':entries[2]['campaign_id'],'purpose':'Mostrar qué escribir'},{'day':'Domingo','piece':entries[3]['campaign_id'],'purpose':'Recordar cómo empezar'}],'activation_dependencies':['Revisión editorial del paquete','Oferta vigente por comuna','Hosting HTTPS y comprobación de bytes','Selección ordenada del piloto; la cola actual no garantiza esta secuencia','Adaptación del carrusel editorial y Story independiente','Verificar acceso real a WhatsApp y atribución']},ensure_ascii=False,indent=2),encoding='utf-8')
print('PACKAGE BUILT',OUT,flush=True)

# Review gallery displays the actual JPEG and MP4 deliverables.
cards=[]
for e in entries:
 media=''
 if e['media_type']=='video':media=f'<video controls preload="metadata" poster="{e["cover"]}" src="{e["video"]}"></video>'
 elif e['media_type']=='carousel':media='<div class="slides">'+''.join(f'<a href="{f}" target="_blank" rel="noopener"><img src="{f}" alt="L?mina {i+1} del carrusel"></a>' for i,f in enumerate(e['images']))+'</div>'
 else:
  f=e.get('image') or e['story_image'];media=f'<a href="{f}" target="_blank" rel="noopener"><img src="{f}" alt="{html.escape(e["title"])}"></a>'
 story=f'<p><a href="{e["story_image"]}">Abrir Story complementaria</a></p>' if e.get('image') and e.get('story_image') else ''
 cards.append(f'<article><p class="label">{html.escape(e["media_type"].upper())} ? PENDIENTE DE REVISI?N</p><h2>{html.escape(e["title"])}</h2>{media}{story}<details><summary>Texto para publicar</summary><pre>{html.escape(e["caption"])}</pre></details></article>')
doc='<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Piloto de gasfiter?a ? ConectaProIA</title><style>body{margin:0;background:#f3f6f1;color:#143f34;font:16px/1.6 system-ui}main{max-width:1300px;margin:auto;padding:32px}h1{font-size:42px;line-height:1.1;letter-spacing:-1.5px}h2{line-height:1.2}.label{font-size:12px;letter-spacing:1px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:25px}article{background:white;border:1px solid #dbe4d6;padding:24px;border-radius:15px}img,video{width:100%;max-height:680px;object-fit:contain;background:#e9efe5}.slides{display:grid;grid-template-columns:1fr 1fr;gap:8px}.slides img{display:block}a{color:#235a39}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.65 system-ui}summary{cursor:pointer;padding:12px 0;font-weight:700}.notice{border-left:4px solid #9dc450;background:#e7efdc;padding:18px}.steps{padding:20px;background:#143f34;color:white;border-radius:10px;margin:25px 0}.steps strong{color:#d4ef79}.muted{font-size:14px;color:#5c6d62}@media(max-width:700px){main{padding:18px}.grid{grid-template-columns:1fr}h1{font-size:32px}article{padding:16px}}</style><main><p class="label">CONECTAPROIA ? CAMPA?A PILOTO LOCAL ? 02 DIC 2026</p><h1>Una necesidad.<br>Un primer mensaje.</h1><p>Archivos reales para revisar: Feed, carrusel, Reel y Stories de gasfiter?a.</p><p class="notice">Paquete deshabilitado. No se ha publicado ni modificado el VPS. El Reel es un ejemplo animado de primer mensaje; no muestra una b?squeda real ni una respuesta del servicio. Las fotograf?as son ilustrativas.</p><div class="steps"><strong>Secuencia propuesta</strong> ? Lunes: necesidad ? Mi?rcoles: gu?a ? Viernes: ejemplo de mensaje ? Domingo: recordatorio. No est? programada.</div><p><a href="piloto_gasfiteria.zip">Descargar paquete completo</a> ? <a href="resumen_visual.jpg">Ver resumen visual</a> ? <a href="manifest.review.json">Ver manifiesto de revisi?n</a></p><div class="grid">'+''.join(cards)+'</div><p class="muted">Para activarlo faltan revisi?n editorial, verificaci?n de oferta vigente, hosting HTTPS, prueba de atribuci?n y soporte de secuencia/carrusel editorial/Story independiente. Los enlaces WhatsApp del caption no sustituyen la comprobaci?n de una v?a clicable desde el perfil.</p></main></html>'
(OUT/'revisar.html').write_text(doc,encoding='utf-8')
