"""Run interactively on the VPS. Password input is hidden and never printed."""
from pathlib import Path
import getpass,json,os,re,smtplib,ssl,tempfile,sys

def main():
 if os.name!='posix' or os.geteuid()!=0:raise SystemExit('Run on the VPS with sudo python3 scripts/configure_report_mail.py')
 if not sys.stdin.isatty():raise SystemExit('Use an interactive SSH terminal (ssh -t); credential entry was not started.')
 user='conecta.pro.ia.2025@gmail.com'
 print('Cuenta remitente: '+user)
 print('Introduce una contraseña de aplicación de Google, NO la contraseña principal.')
 password=getpass.getpass('Contraseña de aplicación (entrada oculta): ').replace(' ','')
 if not re.fullmatch('[a-zA-Z]{16}',password):raise SystemExit('Formato no válido. No se guardó ninguna credencial.')
 try:
  with smtplib.SMTP('smtp.gmail.com',587,timeout=25) as smtp:
   smtp.ehlo();smtp.starttls(context=ssl.create_default_context());smtp.ehlo();smtp.login(user,password)
 except Exception as exc:raise SystemExit('No se pudo autorizar Gmail ('+type(exc).__name__+'). No se guardó la credencial.') from None
 folder=Path('/etc/conectapro-reporting');folder.mkdir(mode=0o700,parents=True,exist_ok=True);os.chmod(folder,0o700)
 fd,name=tempfile.mkstemp(dir=folder,prefix='.gmail-')
 try:
  os.fchmod(fd,0o600)
  with os.fdopen(fd,'w') as stream:json.dump({'username':user,'app_password':password},stream);stream.flush();os.fsync(stream.fileno())
  os.replace(name,folder/'gmail.json')
 finally:Path(name).unlink(missing_ok=True)
 print('Gmail autorizado. Credencial protegida fuera del repositorio. No se envió correo.')
 print('El resumen se enviará a las 21:00, hora de Chile.')
 print('Para generar el primer resumen ahora: sudo systemctl start conectapro-acquisition-audit.service')
if __name__=='__main__':main()
