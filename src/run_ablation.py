"""单步消融实验：显式选择 mock/deepseek，原始回答先落盘再校验。"""
import argparse
import csv
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from time import perf_counter

from .agent import OUTPUT_SCHEMA, run_prar
from .domain import ACTIONS
from .llm_provider import MockProvider, provider_from_env
from .run_experiment import ROOT, config, read, save, verify_replay
from .trajectory import step_evidence, validate_records
from .world_model import WorldModel
from .zhang_prar import records_from_prar

GROUPS = ('G0', 'G3', 'G5')


def now():
    return datetime.now().astimezone().isoformat()


def check(value, schema=OUTPUT_SCHEMA, path='output'):
    """当前处置单使用的类型、必填项、枚举和数组长度；动作另查白名单。"""
    expected = {'object': dict, 'array': list, 'string': str, 'boolean': bool}
    if not isinstance(value, expected[schema['type']]):
        raise ValueError(f'{path}: wrong type')
    if 'enum' in schema and value not in schema['enum']:
        raise ValueError(f'{path}: invalid enum')
    for field in schema.get('required', []):
        if field not in value:
            raise ValueError(f'{path}: missing {field}')
        check(value[field], schema['properties'][field], f'{path}.{field}')
    if 'items' in schema:
        if len(value) < schema.get('minItems', 0):
            raise ValueError(f'{path}: too few items')
        for item in value:
            check(item, schema['items'], path + '[]')


class CaseMock(MockProvider):
    """只用于管道联调，按输入观测构造样例，不读取判卷答案。"""
    def generate(self, messages, tools=None):
        case = json.loads(messages[-1]['content'])['case']
        obs = case['observations'][0]
        normal = obs['type'] == 'no_signal'
        out = json.loads(super().generate(messages))
        out['case_id'] = case['case_id']
        out['event_detection'].update(event_type=obs['type'], status='none' if normal else 'confirmed')
        out['uncertainties'] = case.get('unknown_fields', [])
        if normal:
            out['impact_assessment'] = [dict(affected_node=case['route']['current_node'],
                                             impact='no_material_impact', confidence='high')]
            out['recommended_action'] = 'A2'
            out['human_escalation'].update(required=False, reason='无异常，继续观察')
        for item in [out['event_detection'], *out['impact_assessment'], *out['candidate_actions']]:
            item['evidence_ids'] = [obs['obs_id']]
        return json.dumps(out, ensure_ascii=False)


class Capture:
    def __init__(self, provider, path, case_id):
        self.provider, self.path, self.case_id = provider, path, case_id

    def generate(self, messages, tools=None):
        raw = self.provider.generate(messages, tools=tools)
        self.path.write_text(raw, encoding='utf-8')
        out = json.loads(raw)
        check(out)
        ids = [item['action_id'] for item in out['candidate_actions']]
        if out['case_id'] != self.case_id:
            raise ValueError('case_id mismatch')
        if len(set(ids)) != len(ids) or not set(ids) <= ACTIONS.keys() or out['recommended_action'] not in ids:
            raise ValueError('invalid candidate or recommendation')
        return raw


def run_direct(case, provider, env, run_id):
    payload = {'case': case, 'output_schema': OUTPUT_SCHEMA,
               'format': '只输出 JSON；候选动作 ID 为 A1/A2/A3，推荐其中一个。impact_assessment[].impact 只填写标准标签：arrival_delay、customer_delivery_risk 或 no_material_impact，不写解释句。'}
    output = json.loads(provider.generate([{'role': 'user', 'content': json.dumps(payload, ensure_ascii=False)}]))
    action = output['recommended_action']
    env.step(action, evidence_ids=step_evidence(output, action))
    return output, env.export_trajectory(run_id)['records']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path)
    parser.add_argument('--group', choices=GROUPS)
    parser.add_argument('--case-id')
    parser.add_argument('--data-root', type=Path, default=ROOT / 'data',
                        help='案例数据目录，默认使用仓库 data/')
    args = parser.parse_args()
    mode = os.getenv('LLM_PROVIDER', 'mock').lower().strip()
    provider = CaseMock() if mode == 'mock' else provider_from_env()
    if getattr(provider, 'temperature', 0.2) != 0.2:
        parser.error('LLM_TEMPERATURE must be 0.2')
    cases = [read(p) for p in sorted((args.data_root / 'cases').glob('*.json'))]
    if args.case_id:
        cases = [c for c in cases if c['case_id'] == args.case_id]
    ids = [c['case_id'] for c in cases]
    if not ids or len(set(ids)) != len(ids) or not all(re.fullmatch(r'[A-Za-z0-9_-]+', i) for i in ids):
        parser.error('missing or invalid case IDs')
    groups = [args.group] if args.group else GROUPS
    out = args.out or ROOT / 'outputs' / ('ablation_mock' if mode == 'mock' else 'ablation')
    if out.exists() and any(out.iterdir()):
        parser.error('输出目录非空，请用 --out 指定新目录，避免覆盖实验结果')
    settings = config()
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    manifest = dict(provider=mode, model=getattr(provider, 'model', 'mock'), temperature=0.2,
                    prompt_version='prar-ablation-v3', previous_prompt_version='prar-ablation-v2',
                    prompt_changes=[
                        'G3/G5 提供英文角色代码与中文角色名对照，要求 owner 仅填英文代码。',
                        'G3/G5 按异常类型选主责人，海关查验由关务经理负责，港口拥堵和航线变更由调度主管负责。推荐 A3 时仍按异常类型选择。',
                        'G0 的输入保持不变。原始输出直接判分，不按规则改写模型答案。',
                    ],
                    started_at=now(), cases=ids, groups=groups,
                    commit=commit, runs=[])
    (out / 'raw').mkdir(parents=True)
    failed = 0
    with (out / 'records.jsonl').open('x', encoding='utf-8') as records, \
            (out / 'failed_runs.csv').open('x', encoding='utf-8', newline='') as errors:
        writer = csv.writer(errors)
        for case in cases:
            for group in groups:
                cid = case['case_id']
                rid = f'RUN-{group}-{cid}-01'
                capture = Capture(provider, out / 'raw' / (rid + '.txt'), cid)
                entry = dict(run_id=rid, started_at=now(), success=False)
                start = perf_counter()
                try:
                    env = WorldModel(case, wait_threshold=settings['wait_escalation_threshold_days'])
                    if group == 'G0':
                        output, rows = run_direct(case, capture, env, rid)
                    else:
                        result = run_prar(case, env, capture, group=group, strict=True)
                        rows = records_from_prar(result, rid)
                        output = json.loads(capture.path.read_text(encoding='utf-8'))
                    validate_records(rows)
                    verify_replay(case, rows, settings)
                    record = dict(group=group, output=output, trajectory=rows)
                    records.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + '\n')
                    records.flush()
                    entry['success'] = True
                except Exception as exc:
                    if not failed:
                        writer.writerow(['run_id', 'group', 'case_id', 'error'])
                    failed += 1
                    detail = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
                    writer.writerow([rid, group, cid, detail])
                    errors.flush()
                    print(rid, detail)
                entry.update(elapsed_seconds=round(perf_counter() - start, 3), ended_at=now())
                manifest['runs'].append(entry)
                manifest.update(ended_at=now(), failed=failed, succeeded=len(manifest['runs']) - failed)
                save(out / 'run_manifest.json', manifest)
                print(rid, entry['success'], entry['elapsed_seconds'], 's')
    print(mode, 'total:', len(manifest['runs']), 'failed:', failed)
    return int(bool(failed))


if __name__ == '__main__':
    raise SystemExit(main())
