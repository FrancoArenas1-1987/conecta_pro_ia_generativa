"""Read-only acquisition checks and one daily SMTP report. No paid APIs or publishing."""
from __future__ import annotations
from datetime import datetime,timedelta,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
from urllib.request import urlopen,Request
from email.message import EmailMessage
import json,os,sqlite3,ssl,smtplib,hashlib,statistics
from .campaign_queue import atomic_json
from .publication_checks import phone_from_url
ROOT=Path(__file__).resolve().parents[2]

def load_config():
 c=json.loads((ROOT/'config/acquisition_audit.json').read_text(encoding='utf-8-sig'))
 for key in ['sender','recipient']:
  value=c.get(key,'')
  if '@' not in value or any(x in value for x in ['\r','\n',',',';']):raise ValueError('Invalid report email address')
 return c

class Links(HTMLParser):
 def __init__(self):super().__init__();self.links=[]
 def handle_starttag(self,tag,attrs):
  if tag=='a':
   value=dict(attrs).get('href','')
   if phone_from_url(value):self.links.append(value)

def http_check(url,*,inspect_links=False,expected_phone=None):
 try:
  with urlopen(Request(url,headers={'User-Agent':'ConectaProIA-ReadOnlyAudit/1.0'}),timeout=12) as response:
   status=response.status;body=response.read(1_000_001)
  result={'status':'ok' if status==200 else 'warning','http_status':status}
  if inspect_links:
   parser=Links();parser.feed(body[:1_000_000].decode('utf-8',errors='replace'))
   result.update(whatsapp_links=len(parser.links),expected_contact_found=any(phone_from_url(u)==expected_phone for u in parser.links),whatsapp_references_present=any('CP-' in u.upper() for u in parser.links),html_truncated=len(body)>1_000_000)
   if not result['expected_contact_found']:result['status']='warning'
  return result
 except Exception as exc:return {'status':'unavailable','error_type':type(exc).__name__}

def _connect():
 import psycopg
 return psycopg.connect(host=os.environ['CP_DB_HOST'],port=os.getenv('CP_DB_PORT','5432'),dbname=os.environ['CP_DB_NAME'],user=os.environ['CP_DB_USER'],password=os.environ['CP_DB_PASSWORD'],connect_timeout=5,options='-c default_transaction_read_only=on -c statement_timeout=10000')

def application_metrics(since,until,*,connect=None):
 """Only aggregated values leave SQL; text/phone/name/address columns are never returned."""
 try:
  with (connect or _connect)() as db:
   inbound=db.execute('''SELECT count(*),count(DISTINCT customer_wa_id),
    count(*) FILTER (WHERE processed_at IS NOT NULL),
    count(*) FILTER (WHERE processed_at IS NULL AND created_at<%s-interval '15 minutes'),
    count(*) FILTER (WHERE last_error IS NOT NULL),
    percentile_cont(.5) WITHIN GROUP (ORDER BY extract(epoch FROM (processed_at-created_at))) FILTER (WHERE processed_at IS NOT NULL)
    FROM inbound_messages WHERE created_at>=%s AND created_at<%s''',(until,since,until)).fetchone()
   leads=db.execute('''SELECT count(*),count(*) FILTER (WHERE connected_at IS NOT NULL),
    count(*) FILTER (WHERE contact_helpful IS TRUE),count(*) FILTER (WHERE contact_helpful IS FALSE),
    count(*) FILTER (WHERE EXISTS (SELECT 1 FROM lead_offers o WHERE o.lead_id=leads.id))
    FROM leads WHERE created_at>=%s AND created_at<%s''',(since,until)).fetchone()
   outbound=db.execute('''SELECT count(*),count(*) FILTER (WHERE send_status='failed' OR failed_at IS NOT NULL),
    count(*) FILTER (WHERE delivered_at IS NOT NULL OR read_at IS NOT NULL)
    FROM outbound_messages WHERE sent_at>=%s AND sent_at<%s''',(since,until)).fetchone()
   statuses=db.execute('SELECT status,count(*) FROM leads WHERE created_at>=%s AND created_at<%s GROUP BY status',(since,until)).fetchall()
  return {'status':'available','since':since.isoformat(),'until':until.isoformat(),'inbound_messages':int(inbound[0]),'distinct_inbound_contacts':int(inbound[1]),'processed_messages':int(inbound[2]),'pending_over_15_minutes':int(inbound[3]),'messages_with_recorded_error':int(inbound[4]),'median_processing_seconds':float(inbound[5]) if inbound[5] is not None else None,'requests_created':int(leads[0]),'requests_with_connection_mark':int(leads[1]),'helpful_feedback':int(leads[2]),'unhelpful_feedback':int(leads[3]),'requests_with_recorded_offers':int(leads[4]),'outbound_messages':int(outbound[0]),'outbound_failed':int(outbound[1]),'outbound_delivery_confirmed':int(outbound[2]),'request_status_counts':{str(k):int(v) for k,v in statuses},'limitations':['All application activity, not just Instagram; internal tests are not distinguished by this schema.','Connection marks and offers are recorded application events, not verified contracts.','Processing delay is not necessarily the first customer response time.','Outbound totals can include notifications to providers.']}
 except Exception as exc:return {'status':'unavailable','error_type':type(exc).__name__}

def editorial_status(settings):
 root=Path(settings.output_root)/'instagram/editorial';manifest=root/'manifest.json'
 if not manifest.exists():return {'status':'not_prepared'}
 m=json.loads(manifest.read_text(encoding='utf-8'));attempts=[]
 if (root/'queue.sqlite3').exists():
  with sqlite3.connect((root/'queue.sqlite3').resolve().as_uri()+'?mode=ro',uri=True) as db:attempts=db.execute('SELECT campaign,started_at,status FROM attempts ORDER BY started_at DESC,rowid DESC').fetchall()
 counts={}
 for _,_,state in attempts:counts[state]=counts.get(state,0)+1
 return {'status':'blocked' if any(counts.get(k) for k in ['uncertain','partial','claimed','publishing','recovering']) else 'ready','enabled':m.get('enabled'),'planned_steps':len(m['entries']),'attempt_status_counts':counts,'latest_attempt':dict(zip(['campaign_id','started_at','status'],attempts[0])) if attempts else None}

def stored_insights(settings,now):
 path=Path(settings.output_root)/'instagram/analytics/latest.json'
 if not path.exists():return {'status':'unavailable'}
 d=json.loads(path.read_text(encoding='utf-8'));at=datetime.fromisoformat(d['collected_at'].replace('Z','+00:00'));age=(now-at).total_seconds()/3600
 # Preserve unknown observations, and exclude per-reference details from emailed summaries.
 attribution=d.get('whatsapp_attribution') or {};per=attribution.get('per_reference')
 return {'status':'fresh' if 0<=age<=24 else 'stale','collected_at':at.isoformat(),'age_hours':round(age,2),'records':len(d.get('records',[])),'attribution_status':attribution.get('status','unavailable'),'references_observed':len(per) if isinstance(per,dict) else None,'references_with_contacts':sum(v>0 for v in per.values()) if isinstance(per,dict) else None,'meaning':'Counts of references, not total unique customers; zero attributed does not mean zero enquiries.'}

def instagram_checks(settings,config):
 from .instagram_graph_publisher import InstagramGraphPublisher
 try:
  publisher=InstagramGraphPublisher(settings)
  data=publisher._http(method='GET',path='/'+publisher.ig_user_id,params={'fields':'id,username,website,biography'})
  website=str(data.get('website') or '')
  result={'status':'available','profile_website_present':bool(website),'whatsapp_number_in_bio':config['expected_whatsapp'] in ''.join(c for c in str(data.get('biography','')) if c.isdigit()),'contact_buttons':'not_exposed_by_this_check','media_checked':0,'media_unavailable':0}
  root=Path(settings.instagram_drafts_root)
  paths=sorted(root.glob('campaign_*/draft.json'),key=lambda p:p.parent.name,reverse=True)
  for path in paths:
   if result['media_checked']>=config['maximum_profile_media_checks']:break
   d=json.loads(path.read_text(encoding='utf-8'))
   if not d.get('editorial') or not d.get('post_id'):continue
   try:publisher.fetch_media(media_id=d['post_id'])
   except Exception:result['media_unavailable']+=1
   result['media_checked']+=1
  return result
 except Exception as exc:return {'status':'unavailable','error_type':type(exc).__name__}

def due_review_reminders(settings,config,local_date):
 """Carry reminders forward until accepted; suppress those whose delivery is uncertain."""
 from datetime import date
 date.fromisoformat(local_date)
 handled=set();journal=Path(settings.output_root)/'instagram/analytics/acquisition_audit/mail.sqlite3'
 if journal.exists():
  with sqlite3.connect(journal.resolve().as_uri()+'?mode=ro',uri=True) as db:
   exists=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='review_reminders'").fetchone()
   if exists:handled={r[0] for r in db.execute("SELECT r.id FROM review_reminders r JOIN sends s ON s.day=r.day WHERE s.status IN ('accepted_by_smtp','sending','uncertain','preparing')")}
 reminders=config.get('review_reminders',[])
 ids=[r['id'] for r in reminders]
 if len(ids)!=len(set(ids)):raise ValueError('Review reminder ids must be unique')
 for r in reminders:date.fromisoformat(r['due_date'])
 return [r for r in reminders if r['due_date']<=local_date and r['id'] not in handled]


def create_report(settings,config,*,now=None,check_instagram=True):
 now=now or datetime.now(timezone.utc);since=now-timedelta(hours=24)
 report={'generated_at':now.isoformat(),'local_date':now.astimezone(ZoneInfo(config['timezone'])).date().isoformat(),'window':'rolling_24_hours','website':http_check(config['website'],inspect_links=True,expected_phone=config['expected_whatsapp']),'application_health':http_check(config['health_url']),'application':application_metrics(since,now),'editorial':editorial_status(settings),'insights':stored_insights(settings,now),'instagram':instagram_checks(settings,config) if check_instagram else {'status':'not_checked'},'limitations':['Technical and aggregated audit; does not open WhatsApp, send test messages, reserve services or prove public visibility.','Profile biography, pinned posts and highlights are not edited automatically.','No paid AI calls or automatic content/frequency changes.']}
 alerts=[]
 for key in ['website','application_health']:
  if report[key]['status']!='ok':alerts.append('Revisar '+key)
 if report['application']['status']!='available':alerts.append('Métricas de aplicación no disponibles')
 elif report['application']['pending_over_15_minutes']:alerts.append('Hay mensajes pendientes de procesamiento por más de 15 minutos')
 if report['editorial']['status']=='blocked':alerts.append('Secuencia editorial bloqueada: requiere conciliación')
 if report['insights']['status']!='fresh':alerts.append('Métricas sociales ausentes o desactualizadas')
 if report['instagram']['status']=='unavailable':alerts.append('No se pudo comprobar el perfil de Instagram por API')
 if report['instagram']['status']=='available' and not report['instagram'].get('profile_website_present'):alerts.append('Revisar enlace website del perfil; los botones de contacto no fueron comprobados')
 if (report['editorial'].get('latest_attempt') or {}).get('status')=='failed':alerts.append('El último intento editorial falló antes de completarse')
 report['alerts']=alerts
 report['review_reminders']=due_review_reminders(settings,config,report['local_date'])
 folder=Path(settings.output_root)/'instagram/analytics/acquisition_audit';folder.mkdir(parents=True,exist_ok=True)
 atomic_json(folder/'latest.json',report);atomic_json(folder/(report['local_date']+'.json'),report)
 (folder/'latest.txt').write_text(report_text(report),encoding='utf-8')
 return report

def report_text(r):
 def value(v):return 'No disponible' if v is None else str(v)
 a=r['application'];e=r['editorial'];s=r['insights']
 lines=['ConectaProIA · Auditoría de captación · '+r['local_date'],'Ventana: últimas 24 horas. Horario: America/Santiago.','', 'Web: '+r['website']['status'],'Enlace de WhatsApp esperado en la web: '+value(r['website'].get('expected_contact_found')),'Salud de la aplicación: '+r['application_health']['status'],'Secuencia editorial: '+e['status'],'Publicaciones confirmadas del método (acumulado): '+str(e.get('attempt_status_counts',{}).get('published',0)),'Métricas sociales: '+s['status'],'Atribución de campañas: '+str(s.get('attribution_status','no disponible')),'']
 if a['status']=='available':
  for label,key in [('Contactos distintos que escribieron a la aplicación','distinct_inbound_contacts'),('Mensajes entrantes','inbound_messages'),('Mensajes pendientes >15 minutos','pending_over_15_minutes'),('Mediana de procesamiento (segundos)','median_processing_seconds'),('Solicitudes creadas','requests_created'),('Solicitudes con opciones registradas','requests_with_recorded_offers'),('Solicitudes con marca de conexión','requests_with_connection_mark'),('Respuestas de utilidad positivas','helpful_feedback'),('Respuestas de utilidad negativas','unhelpful_feedback'),('Mensajes salientes con fallo','outbound_failed')]:lines.append(label+': '+value(a.get(key)))
 else:lines.append('Métricas operativas no disponibles: '+a.get('error_type','desconocido'))
 if r.get('review_reminders'):
  lines+=['','RECORDATORIO: REVISAR RESULTADOS DE CONECTAPROIA']
  for reminder in r['review_reminders']:lines+=[reminder['title']+' (fecha prevista: '+reminder['due_date']+')',reminder['instructions']]
  lines+=['Estos recordatorios no cambian publicaciones ni ejecutan un análisis con IA.']
 lines+=['','Alertas:']+(r['alerts'] or ['Sin alertas técnicas en las comprobaciones realizadas.'])
 lines+=['','Interpretación: las cifras de la aplicación incluyen todos los canales y pueden incluir pruebas internas. No demuestran ventas. El tiempo de procesamiento no equivale al tiempo de respuesta. Cero consultas atribuibles no significa cero consultas.','Este informe no realizó conversaciones de prueba, reservas ni cambios en publicaciones.']
 return '\n'.join(lines)

def send_daily(settings,config,report,*,smtp_factory=None):
 """One attempt per local day. Unknown SMTP acceptance never triggers an automatic resend."""
 secret=Path(config['secret_file'])
 if not secret.exists():return {'status':'awaiting_gmail_authorization','sent':False}
 credential=json.loads(secret.read_text(encoding='utf-8'))
 if credential.get('username')!=config['sender'] or not credential.get('app_password'):return {'status':'invalid_mail_configuration','sent':False}
 folder=Path(settings.output_root)/'instagram/analytics/acquisition_audit';folder.mkdir(parents=True,exist_ok=True)
 journal=folder/'mail.sqlite3';date=report['local_date']
 with sqlite3.connect(journal) as db:
  db.execute('CREATE TABLE IF NOT EXISTS sends(day TEXT PRIMARY KEY,status TEXT,message_id TEXT)')
  db.execute('CREATE TABLE IF NOT EXISTS review_reminders(id TEXT PRIMARY KEY,day TEXT NOT NULL)')
  db.execute('BEGIN IMMEDIATE')
  old=db.execute('SELECT status FROM sends WHERE day=?',(date,)).fetchone()
  if old and old[0]!='failed_before_send':return {'status':'already_attempted_'+old[0],'sent':False}
  if old:db.execute('DELETE FROM sends WHERE day=?',(date,))
  message_id='<audit-'+hashlib.sha256((config['sender']+date).encode()).hexdigest()[:24]+'@gmail.com>'
  db.execute('INSERT INTO sends VALUES (?,?,?)',(date,'preparing',message_id))
  for reminder in report.get('review_reminders',[]):db.execute('INSERT OR REPLACE INTO review_reminders VALUES (?,?)',(reminder['id'],date))
 message=EmailMessage();message['From']=config['sender'];message['To']=config['recipient'];message['Subject']=('ConectaProIA · Recordatorio de revisión · ' if report.get('review_reminders') else 'ConectaProIA · Resumen diario · ')+date;message['Message-ID']=message_id;message.set_content(report_text(report))
 sending=False
 try:
  with (smtp_factory or smtplib.SMTP)(config['smtp_host'],config['smtp_port'],timeout=25) as smtp:
   smtp.ehlo();smtp.starttls(context=ssl.create_default_context());smtp.ehlo();smtp.login(credential['username'],credential['app_password'])
   with sqlite3.connect(journal) as db:db.execute('UPDATE sends SET status=? WHERE day=?',('sending',date))
   sending=True;refused=smtp.send_message(message)
   if refused:raise RuntimeError('Mail not accepted for all recipients')
   with sqlite3.connect(journal) as db:db.execute('UPDATE sends SET status=? WHERE day=?',('accepted_by_smtp',date))
   sending=False
  return {'status':'accepted_by_smtp','sent':True,'meaning':'Gmail accepted the message; inbox delivery is not confirmed'}
 except Exception as exc:
  with sqlite3.connect(journal) as db:accepted=db.execute('SELECT status FROM sends WHERE day=?',(date,)).fetchone()[0]=='accepted_by_smtp'
  if accepted:return {'status':'accepted_by_smtp','sent':True,'meaning':'Gmail accepted the message; connection close failed'}
  state='uncertain' if sending else 'failed_before_send'
  # Do not downgrade an already accepted message if QUIT failed.
  with sqlite3.connect(journal) as db:db.execute("UPDATE sends SET status=? WHERE day=? AND status!='accepted_by_smtp'",(state,date))
  return {'status':state,'sent':False,'error_type':type(exc).__name__}
