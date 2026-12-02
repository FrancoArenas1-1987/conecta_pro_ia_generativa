import json,hashlib
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import pytest
from PIL import Image
from conecta_video_ai.campaign_queue import CampaignQueue,run_campaign_slot
from conecta_video_ai.editorial_method import STAGES,materialize,refresh_method_report
from test_campaign_queue import NOW,make_image_service,make_service,runner


def editorial_manifest():
 entries=[{'campaign_id':stage,'enabled':True,'approval_status':'approved'} for stage in STAGES]
 return {'enabled':True,'editorial_method':'v1','editorial_order':list(STAGES),'entries':entries,'min_interval_hours':4,'repeat_after_days':7}


def test_sequence_advances_only_after_success_and_respects_interval(tmp_path):
 q=CampaignQueue(tmp_path);m=editorial_manifest();first=q.claim(m,NOW)
 assert first['campaign']['campaign_id']=='need'
 assert q.claim(m,NOW+timedelta(hours=8)) is None
 q.finish(first['id'],'published')
 assert q.claim(m,NOW+timedelta(hours=3)) is None
 assert q.claim(m,NOW+timedelta(hours=4))['campaign']['campaign_id']=='guide'


@pytest.mark.parametrize('status',['partial','uncertain','publishing','recovering'])
def test_uncertain_step_blocks_entire_sequence(tmp_path,status):
 q=CampaignQueue(tmp_path);m=editorial_manifest();a=q.claim(m,NOW);q.finish(a['id'],status)
 assert q.claim(m,NOW+timedelta(days=30)) is None


def test_failed_before_sending_retries_same_step(tmp_path):
 q=CampaignQueue(tmp_path);m=editorial_manifest();a=q.claim(m,NOW);q.finish(a['id'],'failed')
 assert q.claim(m,NOW+timedelta(hours=4))['campaign']['campaign_id']=='need'


def test_missing_supply_or_approval_never_skips_guide(tmp_path):
 q=CampaignQueue(tmp_path);m=editorial_manifest();a=q.claim(m,NOW);q.finish(a['id'],'published')
 m['entries']=[e for e in m['entries'] if e['campaign_id']!='guide']
 assert q.claim(m,NOW+timedelta(days=8)) is None


def test_sequence_wraps_only_after_repeat_cooldown(tmp_path):
 q=CampaignQueue(tmp_path);m=editorial_manifest()
 for i,stage in enumerate(STAGES):
  a=q.claim(m,NOW+timedelta(hours=4*i));assert a['campaign']['campaign_id']==stage;q.finish(a['id'],'published')
 assert q.claim(m,NOW+timedelta(days=1)) is None
 assert q.claim(m,NOW+timedelta(days=7))['campaign']['campaign_id']=='need'


def test_sequence_claim_is_atomic(tmp_path):
 q=CampaignQueue(tmp_path)
 with ThreadPoolExecutor(max_workers=4) as pool:claims=list(pool.map(lambda _:q.claim(editorial_manifest(),NOW),range(4)))
 assert sum(x is not None for x in claims)==1


def test_history_is_not_reinterpreted_when_plan_changes(tmp_path):
 q=CampaignQueue(tmp_path);m=editorial_manifest();a=q.claim(m,NOW);q.finish(a['id'],'published');m['editorial_order']=['new']
 with pytest.raises(ValueError,match='reconcile'):q.claim(m,NOW+timedelta(days=2))


def test_story_only_never_publishes_feed(tmp_path,monkeypatch):
 service,root,calls=make_image_service(tmp_path,monkeypatch)
 d=json.loads((root/'manifest.json').read_text());d['entries'][0]['media_type']='story';(root/'manifest.json').write_text(json.dumps(d))
 result=run_campaign_slot(service,now=NOW)
 assert calls==['image_story','fb_photo_story'];assert result['draft']['story_id']=='image_story';assert not result['draft'].get('post_id')


def test_editorial_carousel_preserves_slide_order_and_receipt(tmp_path,monkeypatch):
 service,root,calls=make_image_service(tmp_path,monkeypatch)
 d=json.loads((root/'manifest.json').read_text());e=d['entries'][0]
 e.update(media_type='carousel',images=['feed.jpg','feed.jpg'],image_sha256=[e['sha256']]*2,public_image_urls=['https://example.test/one.jpg','https://example.test/two.jpg'])
 e['editorial']={'service_code':'gasfiteria','stage':'guide','method_version':'v1'}
 (root/'manifest.json').write_text(json.dumps(d))
 class Publisher:
  def publish_carousel_post(self,**kw):
   assert kw['image_urls']==e['public_image_urls'];calls.append('carousel');return {'post_id':'album','channel':'instagram_graph_carousel'}
 service._build_instagram_publisher=lambda _:Publisher()
 result=run_campaign_slot(service,now=NOW)
 assert calls==['carousel'];assert result['draft']['post_id']=='album';assert result['draft']['category_id']=='gasfiteria'
 assert result['draft']['editorial']['stage']=='guide'


def test_changed_second_carousel_slide_blocks_before_preflight(tmp_path,monkeypatch):
 service,root,calls=make_image_service(tmp_path,monkeypatch)
 d=json.loads((root/'manifest.json').read_text());e=d['entries'][0]
 e.update(media_type='carousel',images=['feed.jpg','story.jpg'],image_sha256=[e['sha256'],'invalid'],public_image_urls=['https://example.test/one.jpg','https://example.test/two.jpg'])
 (root/'manifest.json').write_text(json.dumps(d))
 with pytest.raises(RuntimeError,match='checksum'):run_campaign_slot(service,now=NOW)
 assert calls==[]


def test_story_receipt_supports_story_id_without_post_id(tmp_path,monkeypatch):
 service,root,calls=make_image_service(tmp_path,monkeypatch)
 d=json.loads((root/'manifest.json').read_text());d['entries'][0]['media_type']='story';(root/'manifest.json').write_text(json.dumps(d))
 class Publisher:
  def publish_story_image(self,**kw):return {'story_id':'story-only'}
  def publish_facebook_story_photo(self,**kw):return {'story_id':'fb-only'}
 service._build_instagram_publisher=lambda _:Publisher()
 assert run_campaign_slot(service,now=NOW)['draft']['story_id']=='story-only'


def render_settings(tmp_path):
 assets=tmp_path/'assets';assets.mkdir();im=assets/'approved.jpg';Image.new('RGB',(1080,1350),'#173b32').save(im)
 settings=SimpleNamespace(output_root=tmp_path/'runs',instagram_publish_assets_root=assets,instagram_public_base_url='https://example.test',instagram_whatsapp_client_url='https://wa.me/56983434503',instagram_post_interval_minutes=240)
 registry=settings.output_root/'instagram/catalog/service_images.json';registry.parent.mkdir(parents=True)
 registry.write_text(json.dumps({'services':{'gasfiteria':{'image':'approved.jpg','status':'approved','active':True,'provider_count':1,'sha256':hashlib.sha256(im.read_bytes()).hexdigest()}}}))
 config={'enabled':False,'method_version':'test','focus_services':['gasfiteria'],'briefs':{'gasfiteria':{'name':'Gasfiteria','headline':'Need a contact?','detail':'Describe the problem.','example':'I need a contact.'}}}
 return settings,config


def test_materialization_is_cached_and_enabling_does_not_change_identity(tmp_path,monkeypatch):
 settings,config=render_settings(tmp_path);calls=[]
 monkeypatch.setenv('EDITORIAL_PUBLIC_ASSETS_ROOT',str(tmp_path/'public'))
 def video(folder,brief):
  calls.append('render');v=folder/'example.mp4';v.write_bytes(b'video');c=folder/'scene.jpg';Image.new('RGB',(1080,1920),'#143f34').save(c);return v,c,[]
 monkeypatch.setattr('conecta_video_ai.editorial_method.render_video',video)
 first=materialize(settings,config);config['enabled']=True;second=materialize(settings,config)
 assert first['config_hash']==second['config_hash'] and second['enabled'] and calls==['render'];assert len(first['entries'])==4
 assert [e['editorial']['stage'] for e in first['entries']]==list(STAGES)
 config['briefs']['gasfiteria']['headline']='Changed'
 with pytest.raises(ValueError,match='reconcile'):materialize(settings,config)


def test_unapproved_source_never_renders(tmp_path,monkeypatch):
 settings,config=render_settings(tmp_path);(settings.instagram_publish_assets_root/'approved.jpg').write_bytes(b'tampered')
 monkeypatch.setattr('conecta_video_ai.editorial_method.render_video',lambda *args:pytest.fail('must not render'))
 with pytest.raises(ValueError,match='source/brief'):materialize(settings,config)


def test_report_preserves_unknown_counts_and_enriches_old_observations(tmp_path,monkeypatch):
 from conecta_video_ai.social_analytics import save_observations
 settings,config=render_settings(tmp_path);monkeypatch.setattr('conecta_video_ai.editorial_method.load_method',lambda:config)
 folder=settings.output_root/'instagram/analytics';draft=settings.output_root/'instagram/drafts/one';draft.mkdir(parents=True)
 (draft/'draft.json').write_text(json.dumps({'post_id':'1','category_id':'gasfiteria','editorial':{'method_version':'v1','service_code':'gasfiteria','stage':'need'},'tracking_code':'CP-ONE'}))
 at=NOW+timedelta(hours=50);record={'platform':'instagram','media_id':'1','format':'feed','timestamp':NOW.isoformat(),'collected_at':at.isoformat(),'metrics':{}}
 save_observations(folder,{'collected_at':at.isoformat(),'records':[record]})
 report=refresh_method_report(settings,now=at)
 g=report['groups'][0];assert g['method_version']=='v1' and g['median_reach'] is None and g['consultations_per_reference']['CP-ONE'] is None
 assert g['evidence_status']=='insufficient_data';assert not report['automatic_frequency_changes']

@pytest.mark.parametrize('outcome',['published','waiting','error'])
def test_active_runner_never_falls_back_to_old_method(runner,monkeypatch,outcome):
 module,service,settings=runner
 monkeypatch.setattr(module,'load_method',lambda:{'enabled':True})
 def forbidden(*a,**k):pytest.fail('Old publishing path must not run')
 service.run_instagram_auto_cycle=forbidden;monkeypatch.setattr(module,'run_campaign_slot',forbidden)
 def editorial(_):
  if outcome=='error':raise RuntimeError('Editorial failure')
  if outcome=='waiting':return {'skipped':True,'reason':'editorial_sequence_waiting','publication':{'status':'skipped'}}
  return {'draft':{'editorial':{'stage':'guide'}},'campaign_id':'editorial','publication':{'status':'ok'}}
 monkeypatch.setattr(module,'run_editorial_slot',editorial)
 if outcome=='error':
  with pytest.raises(SystemExit):module.main()
 else:module.main()
 log=json.loads((settings.output_root/'instagram/automation_hourly_log.jsonl').read_text().splitlines()[-1])
 assert log['ok']==(outcome!='error')


def test_public_sync_excludes_metadata_and_rejects_tampering(tmp_path,monkeypatch):
 from conecta_video_ai.editorial_method import sync_public_assets
 settings,config=render_settings(tmp_path);root=settings.output_root/'instagram/editorial';root.mkdir()
 image=root/'image.jpg';Image.new('RGB',(1080,1350),'#143f34').save(image);digest=hashlib.sha256(image.read_bytes()).hexdigest()
 public=tmp_path/'public';monkeypatch.setenv('EDITORIAL_PUBLIC_ASSETS_ROOT',str(public))
 manifest={'entries':[{'image':'image.jpg','sha256':digest}]}
 sync_public_assets(settings,manifest);assert [p.name for p in public.iterdir()]==[digest+'.jpg']
 (public/(digest+'.jpg')).write_bytes(b'tampered')
 with pytest.raises(ValueError,match='changed'):sync_public_assets(settings,manifest)
