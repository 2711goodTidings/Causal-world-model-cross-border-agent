"""Run from the repository root. No changes to the benchmark or historical G0."""
import csv, json, os, shutil, sys, subprocess
from pathlib import Path
from datetime import datetime
from functools import partial
from unittest.mock import patch

repo = Path.cwd()
sys.path.insert(0, str(repo))
from src import run_ablation as ab, multi_agent as ma
from src.domain import ACTIONS

base = Path(__file__).resolve().parent
g0 = repo / 'outputs/public_real_20261226_214521'
cid = 'CASE-SF-001'
def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def report(root):
    rows = []
    for group in ['G0','G3','G5','MA']:
        folder = root / group
        if not (folder/'run_manifest.json').exists():
            continue
        m = read(folder/'run_manifest.json')
        row = [group,m['provider'],m['model']]
        if m['failed'] or m['succeeded'] != 1:
            rows.append(row+['失败，查看 failed_runs.csv']+['']*7)
            continue
        rec = read(folder/'records.jsonl')
        out = rec['output']
        assert out['case_id']==cid and rec['group']==group
        code = out['recommended_action']
        opt = next(c for c in out['candidate_actions'] if c['action_id']==code)
        proposal = code
        text = opt['action']
        if group=='MA':
            trace = [json.loads(x) for x in next((folder/'traces').glob('*.jsonl')).read_text(encoding='utf8').splitlines()]
            plan = next(t['content'] for t in trace if t['from']=='M3')
            proposal = plan['recommended']
            text = next(c.get('why','未提供理由') for c in plan['candidates'] if c['action_id']==proposal)
        steps = [x['agent_action']['action_id'] for x in rec['trajectory']]
        human = out['human_escalation']
        rows.append(row+[out['event_detection']['status'],proposal,text,code,
                         ' → '.join(a+' '+ACTIONS[a]['name'] for a in steps),
                         str(human['required']),human.get('owner',''),human.get('reason','')])
    with (root/'逐组对照.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['组别','提供方','模型','事件状态','模型推荐','动作原文或MA的M3理由','系统最终编号','仿真动作（领域字典）','建议转人工','主责人','原因（MA为规则）'])
        for row in rows:
            w.writerow(["'"+s if isinstance(s,str) and s.lstrip().startswith(('=','+','-','@')) else s for s in row])

def main(mode):
    if mode=='deepseek' and not os.getenv('DEEPSEEK_API_KEY','').strip():
        sys.exit('当前窗口未设置 DEEPSEEK_API_KEY')
    os.environ.update(LLM_PROVIDER=mode,DEEPSEEK_MODEL='deepseek-chat',LLM_TEMPERATURE='0.2')
    root = base/(mode+'_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    root.mkdir()
    print(root,flush=True)
    shutil.copytree(g0,root/'G0')
    for name in ['source_notes.md','说明.md','pilot.py']:
        shutil.copy2(base/name,root/name)
    data = root/'input'
    case = read(base/'cases/case_public_sf_italy_001.json')
    assert case['case_id']==cid and case['observations'][0]['obs_id']=='OBS-028'
    ma.save_json(data/'cases/public.json',case)
    ma.save_json(data/'context/observations.json',dict(context_version='public-v1',items=[
        dict(case['observations'][0],case_id=cid,status='active')]))
    ma.save_json(data/'context/norms.json',dict(norms=[]))
    ma.save_json(data/'context/topology.json',dict(nodes=[],edges=[]))
    ma.save_json(data/'sources/sources.json',[dict(source_id='SRC-028',status='active',case_id=cid)])
    ctx=dict(case_id=cid,context_version='public-v1',
        **{p.stem:read(p) for p in (data/'context').glob('*.json')})
    ma.save_json(root/'versions.json',dict(current=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        historical_G0=read(g0/'run_manifest.json')['commit'],mode=mode))
    report(root)
    if mode=='archive':
        return
    failed=[]
    for group in ('G3','G5','MA'):
        dst=root/group
        try:
            if group=='MA':
                with patch.object(ma,'DATA',data):
                    ma.run(dst)
            else:
                args=['run_ablation','--group',group,'--data-root',str(data),'--case-id',cid,'--out',str(dst)]
                with patch.object(sys,'argv',args), patch.object(ab,'run_prar',partial(ab.run_prar,context=ctx)):
                    if ab.main():
                        failed.append(group)
        except (Exception,SystemExit) as exc:
            failed.append(group)
            print(group,type(exc).__name__,flush=True)
            (root/(group+'_error.txt')).write_text(type(exc).__name__+': '+str(exc).replace(os.getenv('DEEPSEEK_API_KEY') or '<none>','[redacted]'),encoding='utf8')
        report(root)
    print('Failed:',failed,'Output:',root)
    return int(bool(failed))

if __name__=='__main__':
    if sys.argv[1:] not in (['mock'],['deepseek'],['archive']):
        sys.exit('pilot.py archive|mock|deepseek')
    sys.exit(main(sys.argv[1]))
