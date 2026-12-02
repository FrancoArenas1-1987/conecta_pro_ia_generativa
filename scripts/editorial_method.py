"""Prepare, inspect or report the editorial method. Never calls media_publish."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from conecta_video_ai.settings import load_settings
from conecta_video_ai.editorial_method import load_method,materialize,editorial_root,refresh_method_report
from conecta_video_ai.publication_checks import verify_public_image,verify_public_video

def simulate(settings,manifest):
    """Exercise real guards/media/QC with fake publishers and an isolated journal."""
    import shutil
    from datetime import datetime,timedelta,timezone
    from types import SimpleNamespace
    from conecta_video_ai.campaign_queue import run_campaign_slot,atomic_json
    from conecta_video_ai.instagram_content_engine import InstagramContentEngine
    root=editorial_root(settings)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    sandbox=Path(settings.output_root).parent/'reviews'/('editorial_simulation_'+stamp)
    sandbox.mkdir(parents=True)
    for e in manifest['entries']:
        names=[e[k] for k in ['image','story_image','video','cover'] if e.get(k)]+e.get('images',[])
        for name in names:
            dest=sandbox/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/name,dest)
    atomic_json(sandbox/'manifest.json',{**manifest,'enabled':True})
    calls=[]
    class Publisher:
        def send(self,channel,**kwargs):
            calls.append(channel)
            return {'post_id':'simulation_'+str(len(calls)),'channel':'simulation','published_at':datetime.now(timezone.utc).isoformat()}
        def publish_image_post(self,**kw):return self.send('instagram_feed',**kw)
        def publish_story_image(self,**kw):return self.send('instagram_story',**kw)
        def publish_carousel_post(self,**kw):return self.send('instagram_carousel',**kw)
        def publish_reel_video(self,**kw):return self.send('instagram_reel',**kw)
        def publish_facebook_photo(self,**kw):return self.send('facebook_feed',**kw)
        def publish_facebook_video(self,**kw):return self.send('facebook_video',**kw)
        def publish_facebook_story_photo(self,**kw):return self.send('facebook_story',**kw)
    target={'name':'simulation','meta_page_id':'simulation','meta_instagram_user_id':'simulation','publish_instagram':True,'crosspost_facebook':True,'publish_facebook_story':True}
    service=SimpleNamespace(settings=settings.model_copy(update={'instagram_drafts_root':sandbox/'drafts'}),instagram_engine=SimpleNamespace(_validate_ig_video=lambda **kw:InstagramContentEngine._validate_ig_video(None,**kw)),_load_instagram_publish_targets=lambda:[target],_preflight_publish_targets=lambda rows:(rows,{'simulation':True}),_build_instagram_publisher=lambda _:Publisher())
    start=datetime.now(timezone.utc);steps=[]
    for i,expected in enumerate(manifest['entries']):
        result=run_campaign_slot(service,root=sandbox,now=start+timedelta(hours=i*manifest['min_interval_hours']))
        if not result or result['campaign_id']!=expected['campaign_id']:raise ValueError('Simulation sequence mismatch')
        steps.append(result['draft']['editorial'])
    report={'simulated':True,'real_publishing_calls':0,'steps':steps,'deliveries':calls,'journal':str(sandbox)}
    atomic_json(sandbox/'simulation.json',report)
    return {'steps':len(steps),'simulated_deliveries':len(calls),'real_publishing_calls':0,'report':str(sandbox/'simulation.json')}


def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--prepare',action='store_true',help='Materialize reviewed templates and copy only approved public media; does not publish')
 parser.add_argument('--check-public',action='store_true',help='Read HTTPS bytes and compare against approved hashes')
 parser.add_argument('--report',action='store_true',help='Refresh private evaluation from stored observations only')
 parser.add_argument('--simulate',action='store_true',help='Run the complete sequence with fake publishers in a separate review journal')
 args=parser.parse_args();settings=load_settings();config=load_method();root=editorial_root(settings)
 if args.prepare:manifest=materialize(settings,config)
 else:manifest=json.loads((root/'manifest.json').read_text()) if (root/'manifest.json').exists() else None
 checks=0
 if args.check_public:
  if not manifest:raise ValueError('Prepare the editorial plan first')
  for e in manifest['entries']:
   checks_list=[]
   for k,h,u in [('image','sha256','public_image_url'),('story_image','story_sha256','public_story_image_url'),('video','sha256','public_video_url')]:
    if k in e:checks_list.append((e[k],e[h],e[u]))
   checks_list+=list(zip(e.get('images',[]),e.get('image_sha256',[]),e.get('public_image_urls',[])))
   for name,digest,url in checks_list:
    verifier=verify_public_video if name.endswith('.mp4') else verify_public_image
    verifier(url,sha256=digest,size_bytes=(root/name).stat().st_size);checks+=1
 simulation=simulate(settings,manifest) if args.simulate and manifest else None
 if args.report:refresh_method_report(settings)
 print(json.dumps({'enabled':config['enabled'],'prepared':manifest is not None,'entries':len(manifest['entries']) if manifest else 0,'plan_id':manifest.get('config_hash') if manifest else None,'public_assets_checked':checks,'publishing_called':False,'simulation':simulation,'private_report':str(Path(settings.output_root)/'instagram/analytics/editorial_method.html')},ensure_ascii=False))
if __name__=='__main__':main()
