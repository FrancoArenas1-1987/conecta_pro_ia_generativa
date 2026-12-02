import io,json,sqlite3
from pathlib import Path
from types import SimpleNamespace
from datetime import datetime,timezone
import pytest
from conecta_video_ai.acquisition_audit import http_check,send_daily,application_metrics,create_report,report_text


def fixture(tmp_path):
 secret=tmp_path/'secret.json';secret.write_text(json.dumps({'username':'sender@gmail.com','app_password':'abcdefghijklmnop'}))
 settings=SimpleNamespace(output_root=tmp_path/'runs')
 config={'secret_file':str(secret),'sender':'sender@gmail.com','recipient':'owner@gmail.com','smtp_host':'smtp.gmail.com','smtp_port':587}
 report={'local_date':'2026-12-02','website':{'status':'ok','expected_contact_found':True},'application_health':{'status':'ok'},'application':{'status':'unavailable'},'editorial':{'status':'ready'},'insights':{'status':'fresh'},'alerts':[]}
 return settings,config,report

class SMTP:
 calls=[];failure=None
 def __init__(self,*a,**kw):self.tls=False
 def __enter__(self):return self
 def __exit__(self,*a):
  if self.failure=='quit':raise OSError('close failed')
 def ehlo(self):pass
 def starttls(self,*,context):self.tls=True
 def login(self,*a):
  assert self.tls
  if self.failure=='login':raise OSError('login failed')
 def send_message(self,message):
  self.calls.append(message)
  if self.failure=='send':raise TimeoutError('unknown acknowledgement')
  return {}

@pytest.fixture(autouse=True)
def reset():SMTP.calls=[];SMTP.failure=None


def test_daily_email_only_to_confirmed_recipient_and_deduplicates(tmp_path):
 s,c,r=fixture(tmp_path)
 assert send_daily(s,c,r,smtp_factory=SMTP)['status']=='accepted_by_smtp'
 assert send_daily(s,c,r,smtp_factory=SMTP)['status']=='already_attempted_accepted_by_smtp'
 assert len(SMTP.calls)==1;assert SMTP.calls[0]['To']=='owner@gmail.com';assert SMTP.calls[0]['From']=='sender@gmail.com'
 assert 'abcdefghijklmnop' not in SMTP.calls[0].as_string()


def test_missing_authorization_never_connects_smtp(tmp_path):
 s,c,r=fixture(tmp_path);Path(c['secret_file']).unlink()
 def forbidden(*a,**k):pytest.fail('No credentials: must not connect')
 assert send_daily(s,c,r,smtp_factory=forbidden)['status']=='awaiting_gmail_authorization'
 assert not (s.output_root/'instagram/analytics/acquisition_audit/mail.sqlite3').exists()


def test_unknown_smtp_acceptance_is_quarantined(tmp_path):
 s,c,r=fixture(tmp_path);SMTP.failure='send'
 assert send_daily(s,c,r,smtp_factory=SMTP)['status']=='uncertain'
 assert send_daily(s,c,r,smtp_factory=SMTP)['status']=='already_attempted_uncertain'
 assert len(SMTP.calls)==1


def test_authentication_failure_can_retry_without_duplicate_send(tmp_path):
 s,c,r=fixture(tmp_path);SMTP.failure='login'
 assert send_daily(s,c,r,smtp_factory=SMTP)['status']=='failed_before_send';assert SMTP.calls==[]
 SMTP.failure=None
 assert send_daily(s,c,r,smtp_factory=SMTP)['status']=='accepted_by_smtp';assert len(SMTP.calls)==1


def test_quit_failure_does_not_downgrade_accepted_email(tmp_path):
 s,c,r=fixture(tmp_path);SMTP.failure='quit'
 assert send_daily(s,c,r,smtp_factory=SMTP)['status']=='accepted_by_smtp'
 assert len(SMTP.calls)==1


def test_wrong_sender_credentials_are_not_used(tmp_path):
 s,c,r=fixture(tmp_path);c['sender']='other@gmail.com'
 assert send_daily(s,c,r,smtp_factory=SMTP)['status']=='invalid_mail_configuration';assert SMTP.calls==[]


def test_website_audit_detects_actual_contact_link_without_clicking(monkeypatch):
 class Response(io.BytesIO):status=200
 calls=[]
 def get(request,**kw):calls.append(request.full_url);return Response(b'<a href="https://wa.me/56983434503">Contacto</a>')
 monkeypatch.setattr('conecta_video_ai.acquisition_audit.urlopen',get)
 r=http_check('https://example.test',inspect_links=True,expected_phone='56983434503')
 assert r['status']=='ok' and r['expected_contact_found'];assert calls==['https://example.test'];assert not r['whatsapp_references_present']


def test_missing_contact_is_warning_not_assumed_available(monkeypatch):
 class Response(io.BytesIO):status=200
 monkeypatch.setattr('conecta_video_ai.acquisition_audit.urlopen',lambda *a,**k:Response(b'<html>No link</html>'))
 assert http_check('https://example.test',inspect_links=True,expected_phone='56983434503')['status']=='warning'


def test_database_error_stays_unknown_without_error_details():
 def fail():raise RuntimeError('password=secret database unavailable')
 now=datetime.now(timezone.utc);result=application_metrics(now,now,connect=fail)
 assert result=={'status':'unavailable','error_type':'RuntimeError'}


def test_audit_persists_private_report_without_email_or_publication(tmp_path,monkeypatch):
 s,c,r=fixture(tmp_path);c.update(timezone='America/Santiago',website='https://example.test',health_url='https://example.test/health',expected_whatsapp='56983434503')
 monkeypatch.setattr('conecta_video_ai.acquisition_audit.http_check',lambda *a,**kw:{'status':'ok'})
 monkeypatch.setattr('conecta_video_ai.acquisition_audit.application_metrics',lambda *a:{'status':'unavailable'})
 monkeypatch.setattr('conecta_video_ai.acquisition_audit.editorial_status',lambda *a:{'status':'blocked'})
 monkeypatch.setattr('conecta_video_ai.acquisition_audit.stored_insights',lambda *a:{'status':'stale'})
 report=create_report(s,c,now=datetime(2026,12,3,1,tzinfo=timezone.utc),check_instagram=False)
 assert report['local_date']=='2026-12-02';assert len(report['alerts'])==3;assert SMTP.calls==[]
 assert (s.output_root/'instagram/analytics/acquisition_audit/latest.txt').exists()
 assert 'no significa cero consultas' in report_text(report)


def test_review_reminder_is_due_on_local_date_and_carries_forward(tmp_path):
 from conecta_video_ai.acquisition_audit import due_review_reminders
 s,c,r=fixture(tmp_path);c['review_reminders']=[{'id':'review','due_date':'2026-12-09','title':'Review','instructions':'Check results'}]
 assert due_review_reminders(s,c,'2026-12-08')==[]
 assert len(due_review_reminders(s,c,'2026-12-09'))==1
 assert len(due_review_reminders(s,c,'2026-12-10'))==1


def test_accepted_reminder_is_not_included_again(tmp_path):
 from conecta_video_ai.acquisition_audit import due_review_reminders
 s,c,r=fixture(tmp_path);c['review_reminders']=[{'id':'review','due_date':'2026-12-02','title':'Review','instructions':'Check results'}]
 r['review_reminders']=due_review_reminders(s,c,'2026-12-02')
 assert send_daily(s,c,r,smtp_factory=SMTP)['sent']
 assert 'Recordatorio' in SMTP.calls[0]['Subject']
 assert 'Check results' in SMTP.calls[0].get_content()
 assert due_review_reminders(s,c,'2026-12-03')==[]


def test_uncertain_reminder_is_not_automatically_resent(tmp_path):
 from conecta_video_ai.acquisition_audit import due_review_reminders
 s,c,r=fixture(tmp_path);c['review_reminders']=[{'id':'review','due_date':'2026-12-02','title':'Review','instructions':'Check results'}]
 r['review_reminders']=due_review_reminders(s,c,'2026-12-02');SMTP.failure='send'
 assert send_daily(s,c,r,smtp_factory=SMTP)['status']=='uncertain'
 assert due_review_reminders(s,c,'2026-12-03')==[]


def test_authentication_failure_does_not_lose_the_reminder(tmp_path):
 from conecta_video_ai.acquisition_audit import due_review_reminders
 s,c,r=fixture(tmp_path);c['review_reminders']=[{'id':'review','due_date':'2026-12-02','title':'Review','instructions':'Check results'}]
 r['review_reminders']=due_review_reminders(s,c,'2026-12-02');SMTP.failure='login'
 assert send_daily(s,c,r,smtp_factory=SMTP)['status']=='failed_before_send'
 assert len(due_review_reminders(s,c,'2026-12-03'))==1
