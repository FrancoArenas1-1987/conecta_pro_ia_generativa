"""Daily read-only report; --send emails only the configured report recipient."""
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from conecta_video_ai.settings import load_settings
from conecta_video_ai.acquisition_audit import load_config,create_report,send_daily
from conecta_video_ai.campaign_queue import atomic_json

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--send',action='store_true');args=parser.parse_args()
 settings=load_settings();config=load_config()
 if not config['enabled']:print(json.dumps({'skipped':True,'reason':'audit_disabled'}));return
 report=create_report(settings,config);delivery=send_daily(settings,config,report) if args.send else {'status':'not_requested','sent':False}
 atomic_json(Path(settings.output_root)/'instagram/analytics/acquisition_audit/delivery.json',{'date':report['local_date'],**delivery})
 print(json.dumps({'audit_completed':True,'alerts':report['alerts'],'delivery':delivery,'private_report':str(Path(settings.output_root)/'instagram/analytics/acquisition_audit/latest.txt')},ensure_ascii=False))
 if args.send and delivery['status'] in ['uncertain','failed_before_send','invalid_mail_configuration']:raise SystemExit(1)
if __name__=='__main__':main()
