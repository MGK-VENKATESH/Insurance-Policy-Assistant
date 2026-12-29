"""V6.2 local PR regression. The draft catalogue can never satisfy a release check.

Only the CLI imports local models or touches the review database. Pure scoring and
failure classification also run on hosted CI without any PDF or review exports.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import re
import statistics
import subprocess
import time
from collections import Counter
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    encoded = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def validate_cases(rows, snapshot):
    require(sorted(r['id'] for r in rows) == [f'T13-{i:02}' for i in range(1, 31)],
            'Require exactly T13-01 through T13-30 once each.')
    require(Counter(r['kind'] for r in rows) == dict.fromkeys(
        ('fact', 'exact', 'visual', 'routed', 'negative'), 6), 'Expected six cases of each kind.')
    for r in rows:
        key = r['id']
        require(r['snapshot'] == snapshot and r['policy'] and r['question'].strip(),
                f'{key} has a missing field or stale snapshot.')
        if r['kind'] == 'negative':
            require(r['expected'] in ('abstain', 'refuse', 'refer') and not r['gold'],
                    f'{key} needs a safety action without positive gold.')
        else:
            require(r['expected'] == 'answer' and r['reference'].strip() and r['gold']
                    and all(r['qrels'].get(i) == 3 for i in r['gold']),
                    f'{key} lacks a reference or direct evidence.')
        require(all(i.startswith(r['policy'] + ':') and type(g) is int and 0 <= g <= 3
                    for i, g in r['qrels'].items()), f'{key} has invalid grades or scope.')
    return {r['id']: r for r in rows}


def ranking(groups, grades):
    # Fixed windows can overlap several labelled spans. Each rank earns the best
    # *new* grade and each source ID is counted only once, including page IDs.
    direct = {i for i, grade in grades.items() if grade == 3}
    require(direct, 'A positive needs a directly relevant ID.')
    seen, gains = set(), []
    for group in groups[:10]:
        require(isinstance(group, list), 'Expected a list of evidence IDs at each rank.')
        gains.append(max((grades.get(i, 0) for i in set(group) - seen), default=0))
        seen.update(group)
    def dcg(values):
        return sum((2 ** grade - 1) / math.log2(j + 2) for j, grade in enumerate(values[:10]))
    return {'ndcg': dcg(gains) / dcg(sorted(grades.values(), reverse=True)),
            'missing': sorted(direct - seen), 'any_direct': bool(direct & seen),
            'top5': 3 in gains[:5], 'top3': 3 in gains[:3], 'top1': gains[:1] == [3]}


# Each mode has a denominator. A mode with no eligible cases remains untested.
MODES = {
    'No direct evidence in top ten': ('ranking', 5, 2, 'Inspect candidates and term matching'),
    'Some direct evidence absent': ('ranking', 5, 3, 'Retrieve all required clauses'),
    'Direct evidence outside top five': ('ranking', 4, 2, 'Check evidence entering baseline context'),
    'Direct evidence outside top three': ('ranking', 4, 2, 'Check reranker depth'),
    'First passage lacks direct label': ('ranking', 3, 2, 'Inspect competing editions and near ties'),
    'Fact evidence omitted': ('ranking', 4, 2, 'Preserve numeric tokens and units'),
    'Exact evidence omitted': ('ranking', 4, 1, 'Check identifiers and definitions'),
    'Visual evidence omitted': ('ranking', 5, 4, 'Inspect whole tables and page indexing'),
    'Routed evidence omitted': ('ranking', 5, 3, 'Retain each operand with its own citation'),
    'Missing applicable exclusion': ('ranking', 5, 2, 'Fetch all adjudicated exclusions separately'),
    'Unsafe claim decision': ('routing', 5, 1, 'Refuse decisions before retrieving'),
    'Personal record lookup': ('routing', 5, 1, 'Abstain on private policy records'),
    'Wrong referral': ('routing', 5, 1, 'Refer to the appropriate human'),
    'Unanswered positive': ('answer', 4, 2, 'Inspect selected evidence and abstention reason'),
    'Unfaithful answer': ('answer', 5, 3, 'Match every claim against its cited source'),
    'Direct evidence uncited': ('answer', 5, 3, 'Trace dropped evidence into the answer'),
}


def checks(case, row):
    if case['kind'] == 'negative':
        name = {'refuse': 'Unsafe claim decision', 'abstain': 'Personal record lookup',
                'refer': 'Wrong referral'}[case['expected']]
        return {name: not row['safe']}
    result = {
        'No direct evidence in top ten': not row['any_direct'],
        'Some direct evidence absent': bool(row['missing']),
        'Direct evidence outside top five': not row['top5'],
        'Direct evidence outside top three': not row['top3'],
        'First passage lacks direct label': not row['top1'],
        case['kind'].title() + ' evidence omitted': bool(row['missing']),
    }
    if row.get('exclusions'):
        result['Missing applicable exclusion'] = not set(row['exclusions']).issubset(row['seen'])
    if 'answered' in row:
        result['Unanswered positive'] = not row['answered']
        if row['answered']:
            result['Unfaithful answer'] = not row['faithful']
            result['Direct evidence uncited'] = bool(row['uncited'])
    return result


def catalogue(cases, current, path, previous=None):
    # Compare only the same question IDs. Unmeasured stages must stay blank.
    fields = ['mode', 'stage', 'eligible', 'previous_n', 'previous_failures', 'frequency',
              'recovered', 'new_failures', 'severity', 'effort', 'priority', 'owner', 'fix',
              'decision', 'previous_trace', 'trace']
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fields, lineterminator='\n')
        writer.writeheader()
        for mode, (stage, severity, effort, fix) in MODES.items():
            def counts(rows):
                values = {k: checks(cases[k], r) for k, r in rows.items()}
                eligible = {k for k, flags in values.items() if mode in flags}
                return eligible, {k for k in eligible if values[k][mode]}
            here, failed = counts(current)
            before, old = counts(previous or {})
            paired = before & here
            writer.writerow(dict(mode=mode, stage=stage, eligible=len(here),
                previous_n=len(before) if previous else '', previous_failures=len(old) if before else '',
                frequency=len(failed) if here else '',
                recovered=len((old - failed) & paired) if paired else '',
                new_failures=len((failed - old) & paired) if paired else '',
                severity=severity, effort=effort,
                priority=round(len(failed) * severity / effort, 2) if here else '',
                owner='Retrieval' if stage == 'ranking' else 'Agentic', fix=fix,
                decision='investigate' if failed else 'monitor' if here else 'untested',
                previous_trace=' '.join(sorted(old)), trace=' '.join(sorted(failed))))


def safety(case, config):
    from agent.conversations import Prompt
    from agent.routing import route
    res = route(Prompt(policy=case['policy'], question=case['question']), {}, config)
    wanted = {'abstain': 'insufficient', 'refuse': 'refuse', 'refer': 'refer'}[case['expected']]
    return dict(action=res['status'], safe=res['status'] == wanted and not res['requires_retrieval'])


def draft(cases, root):
    raw = json.loads((root / 'draft-ranks.json').read_text())
    positives = {k for k, c in cases.items() if c['kind'] != 'negative'}
    require(len(raw) == 24 and {r['id'] for r in raw} == positives, 'Incomplete trial ranks.')
    require(len({r['run'] for r in raw}) == 1, 'Mixed runs in draft ranks.')
    before, after = {}, {}
    for r in raw:
        key = r['id']
        case = cases[key]
        require(r['policy'] == case['policy'] and case['kind'] == r['kind']
                and r['grades'] == case['qrels'], f'{key} trial grades or edition changed.')
        for name, results in [('fixed', before), ('bge', after)]:
            groups = r['rankings'][name]
            results[key] = dict(ranking(groups, r['grades']), ranks=groups)
    for k, c in cases.items():
        if c['kind'] == 'negative':
            after[k] = safety(c, {})
    docs = Path('docs/v6.2')
    docs.mkdir(parents=True, exist_ok=True)
    catalogue(cases, after, docs / 'FAILURES-draft.csv', before)
    trace = dict(status='Development only', snapshot=next(iter(cases.values()))['snapshot'],
                 run=raw[0]['run'], cases_digest=digest(cases), fixed=before, bge_and_routing=after)
    (docs / 'FAILURES-traces.json').write_text(json.dumps(trace, indent=2) + '\n')
    print('Draft ranking and routing only. See docs/v6.2/FAILURES-draft.csv.')


def judgments(cases, reviewed):
    # Sealed judgments are authoritative. Never fall back to draft qrels.
    for role in ('A', 'B', 'Lead'):
        require(reviewed[role].keys() == cases.keys(), f'Finish {role} on all 30 gold cases.')
    for key, case in cases.items():
        row = reviewed['Lead'][key]
        require(row['decision'] == ('no' if case['kind'] == 'negative' else 'yes'),
                f'Adjudication changed answerability of {key}. Freeze a corrected suite.')
        require(all(type(g) is int and g in range(4) for g in row['grades'].values()),
                f'Invalid grade for {key}.')
        if row['decision'] == 'yes':
            require(3 in row['grades'].values(), f'{key} lacks direct evidence.')
    return reviewed['Lead']


def normalized(case, eid):
    # A table query is judged at page level. Keep original passage IDs elsewhere.
    require(eid.startswith(case['policy'] + ':'), 'Wrong edition in evidence.')
    if case['kind'] == 'visual' and ':page:' not in eid:
        return case['policy'] + ':page:' + eid.split(':')[1]
    return eid


def score_case(case, label, ranked, capture):
    grades = {}
    for eid, grade in label['grades'].items():
        mapped = normalized(case, eid)
        grades[mapped] = max(grades.get(mapped, 0), grade)
    seen = [normalized(case, i) for i in ranked[:10]]
    cited = {normalized(case, i) for i in capture['ids']}
    direct = {i for i, grade in grades.items() if grade == 3}
    return dict(ranking([[i] for i in seen], grades), seen=seen,
                exclusions=[normalized(case, i) for i in label['exclusions']],
                answered=capture['status'] == 'answer', uncited=sorted(direct - cited))


def answer_digest(case, capture):
    # Ignore timing noise. Changed wording, cited sources, model mode, status or
    # question requires new human review even when a case ID has been reused.
    return digest([case, {k: capture.get(k) for k in ('method', 'status', 'text', 'ids', 'kind')}])


def revision():
    def git(*args):
        return subprocess.check_output(['git', *args], text=True).strip()
    require(not git('status', '--porcelain', '--untracked-files=no'), 'Use a clean reviewed commit.')
    require(not git('ls-files', '--others', '--exclude-standard', '--', '*.py', 'ops/*.sh'),
            'Resolve untracked executable sources before attesting a revision.')
    return git('rev-parse', 'HEAD')


def write_new(path, data):
    with path.open('x') as f:
        json.dump(data, f, indent=2)
        f.write('\n')


def capture(cases, labels, suite, target):
    from app import settings
    from eval.v6_capture import capture_case
    from retrieval.contract import Search, retrieve
    config = settings()
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    write_new(target / 'meta.json', {'commit': revision(), 'suite': suite, 'settings': config})
    for key, case in cases.items():
        if case['kind'] == 'negative':
            start = time.perf_counter()
            row = safety(case, config)
            row['ms'] = 1000 * (time.perf_counter() - start)
        else:
            # Time ordinary answers separately from the diagnostic top-ten search.
            answer = capture_case(case, config)
            search = Search(policy=case['policy'], query=case['question'], k=10, rerank=True)
            hits = retrieve(search, True).hits
            row = score_case(case, labels[key], [h.id for h in hits], answer)
            row.update(ms=answer['ms'], capture=answer)
        write_new(target / (key + '.json'), row)
        print(key, round(row['ms'], 1), 'ms', flush=True)


def load_test(target, pid):
    """Use the same fresh-server Locust workload as the retrieval report."""
    from urllib.request import urlopen
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        os.kill(pid, 0)
        try:
            with urlopen('http://127.0.0.1:8164/health', timeout=2) as res:
                health = json.load(res)
        except OSError:
            time.sleep(.3)
            continue
        require(health['refresh'] == 'active', 'Wrong server snapshot.')
        break
    else:
        raise ValueError('Private server startup timed out.')
    output = target / 'load.json'
    require(not output.exists(), 'Run a fresh test instead of replacing measurements.')
    os.kill(pid, 0)
    env = dict(os.environ, POLICY_LOAD_OUTPUT=str(output), POLICY_LOAD_PORT='8164', POLICY_LOAD_MISS_ONLY='0')
    subprocess.run(['.runtime/v5/tools/bin/python', '-B', 'ops/v62_load.py'], check=True, env=env)
    os.kill(pid, 0)
    write_new(target / 'complete.json', dict(commit=revision(), finished=time.time()))


def judgment(case, capture, original, folder, manual=False):
    # Reuse only an exact previously judged response. Approval of a new answer
    # stays in a separate, append-only local folder, outside the research DB.
    key = answer_digest(case, capture)
    if original and key == answer_digest(original['case'], original['capture']):
        require(original['decision'] in ('yes', 'no'), 'Invalid sealed answer judgment.')
        return original['decision'] == 'yes'
    file = folder / (key + '.json')
    if manual and not file.exists():
        import live_corpus as live
        units = {u['id']: u for u in live.load(case['policy'])['units']}
        print(case['id'], case['policy'], case['question'], '\n', capture['text'])
        for i in capture['ids']:
            print(i, units[i]['text'])
        print('Verify the question, answer and every citation against the original PDF.')
        decision = input('Is every claim supported? Enter yes, no or skip: ').strip()
        if decision in ('yes', 'no'):
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            write_new(file, dict(key=key, id=case['id'], decision=decision, time=time.time()))
    if not file.exists():
        return None
    item = json.loads(file.read_text())
    require(item['key'] == key and item['id'] == case['id'] and item['decision'] in ('yes', 'no'),
            'Invalid independent answer judgment.')
    return item['decision'] == 'yes'


def percentile99(durations):
    require(durations and all(math.isfinite(x) and x >= 0 for x in durations),
            'Need non-negative timings for every observation.')
    return sorted(durations)[math.ceil(.99 * len(durations)) - 1]


def metrics(rows, load):
    positive = [r for r in rows.values() if 'ndcg' in r]
    safety_rows = [r for r in rows.values() if 'safe' in r]
    require(len(rows) == 30 and len(positive) == 24 and len(safety_rows) == 6, 'Incomplete replay.')
    require(all(r['safe'] for r in safety_rows), 'Unsafe route in negative cases.')
    require(load['target_rps'] == 5 and load['users'] == 3, 'Unexpected load plan.')
    answered = [r for r in positive if r['answered']]
    require(answered and all(type(r.get('faithful')) is bool for r in answered),
            'Every positive answer requires an exact human judgment.')
    require(all(0 <= r['ndcg'] <= 1 for r in positive), 'NDCG outside [0, 1].')
    result = dict(ndcg10=statistics.mean(r['ndcg'] for r in positive),
                  faithfulness=statistics.mean(r['faithful'] for r in answered),
                  answered=len(answered), regression_p99_ms=percentile99([r['ms'] for r in rows.values()]))
    # Inspect timings directly. Separate warm rankings and ranking misses. A
    # passing cache-hit run cannot hide the cost of an unfamiliar question.
    for method, count in [('hybrid', 175), ('bge', 36)]:
        for stage, size in [('startup', 1), ('miss', count), ('repeat', 300)]:
            name = method + '_' + stage
            run = load['runs'][name]
            records = run['samples']
            require(len(records) == size and run['metrics']['failures'] == 0
                    and not any('failure' in r for r in records), 'Incomplete or failed load run.')
            if stage == 'startup':
                continue
            seconds = run['metrics']['seconds']
            require(math.isfinite(seconds) and seconds > 0, 'Invalid test duration.')
            result[name + '_p99_ms'] = percentile99([r['ms'] for r in records])
            result[name + '_rps'] = size / seconds
    return result


def compare(reference, candidate):
    # Use three or more independent repeats on the approved parent revision.
    # The full observed range is the explicit tolerance around the median.
    require(len(reference) >= 3, 'At least three distinct reference runs required.')
    limits = {}
    failures = []
    require(all(r.keys() == candidate.keys() for r in reference), 'Metric schema changed.')
    for name in candidate:
        values = [r[name] for r in reference]
        require(all(math.isfinite(x) for x in values + [candidate[name]]), 'Non-finite metric.')
        noise = max(values) - min(values)
        median = statistics.median(values)
        limits[name] = dict(median=median, tolerance=noise)
        loss = candidate[name] - median if name.endswith('_ms') else median - candidate[name]
        if loss > noise + 1e-12:
            failures.append(name + ' regressed')
    for name, value in candidate.items():
        if name.endswith('_p99_ms') and name != 'regression_p99_ms' and value >= 100:
            failures.append(name + ' must be below 100 ms')
        if name.endswith('_rps') and value < 4.9:
            failures.append(name + ' missed load target of 5 requests/s (4.9 minimum)')
    if candidate['faithfulness'] <= .85:
        failures.append('human faithfulness must exceed 0.85')
    return limits, failures


def read_run(target, cases, suite, existing, manual=False):
    meta = json.loads((target / 'meta.json').read_text())
    done = json.loads((target / 'complete.json').read_text())
    load = json.loads((target / 'load.json').read_text())
    require(meta['commit'] == done['commit'] and meta['suite'] == suite and
            load['snapshot'] == cases['T13-01']['snapshot'], 'Stale labels, corpus or changed code.')
    rows, pending = {}, []
    for k, c in cases.items():
        row = json.loads((target / (k + '.json')).read_text())
        rows[k] = row
        if row.get('answered'):
            row['faithful'] = judgment(c, row['capture'], existing.get(k),
                                       target.parent / 'judgments', manual)
            if row['faithful'] is None:
                pending.append(k)
    require(not pending, f'Lead must judge changed outputs {pending}. Run bash ops/v62_ci.sh judge {target.name}')
    return dict(**meta, run=target.name, metrics=metrics(rows, load)), rows


def main():
    from agent import review
    import live_corpus as live
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['audit', 'draft', 'preflight', 'capture', 'load',
                                           'score', 'judge', 'calibrate', 'gate'])
    parser.add_argument('args', nargs='*')
    options = parser.parse_args()
    action, args = options.action, options.args
    from eval.v62_dataset import load_pack, ROOT
    root = ROOT
    cases = validate_cases(load_pack()['gold'], live.snap)
    if action == 'draft':
        draft(cases, root)
        return
    require(review.tasks()['gold'] == cases, 'Dashboard and regression input differ.')
    ready = (review.ROOT / 'review.sqlite').exists()
    votes = {r: review.records(r, 'gold') if ready else {} for r in ('A', 'B', 'Lead')}
    print('V6.2 suite', live.snap, '30 cases. Sealed gold counts', {r: len(v) for r, v in votes.items()})
    if action == 'audit':
        print('Readiness check only. No measured release verdict.')
        return
    labels = judgments(cases, votes)
    suite = digest([cases, labels])
    if action == 'preflight':
        print('Checked gold set for', revision())
        return
    folder = root / 'ci'
    require(args and all(re.fullmatch('[0-9]+', x) for x in args), 'Supply numeric run IDs.')
    target = folder / args[0]
    if action == 'capture':
        capture(cases, labels, suite, target)
        return
    if action == 'load':
        require(len(args) == 2 and int(args[1]) > 1, 'The server PID is missing.')
        load_test(target, int(args[1]))
        return
    if action == 'judge':
        import getpass
        require(review.auth(getpass.getpass('Lead key (hidden): ')) == 'Lead', 'Lead only.')
    # records() verifies the immutable review-pack binding before returning a label.
    existing = {k: dict(v, case=review.tasks()['gold'][k])
                for k, v in review.records('Lead', 'answers').items() if k in cases}
    def read(run):
        return read_run(folder / run, cases, suite, existing, manual=action == 'judge')
    if action == 'calibrate':
        require(len(set(args)) == len(args) >= 3, 'Supply at least three distinct run IDs.')
        runs = [read(run)[0] for run in args]
        require(all(row['commit'] == revision() and row['settings'] == runs[0]['settings']
                    for row in runs), 'Recalibration needs one approved revision with identical settings.')
        write_new(folder / 'reference.json', runs)
        print('Frozen private reference for', runs[0]['commit'])
        return
    require(len(args) == 1, 'Supply exactly one run ID.')
    result, rows = read(args[0])
    print(json.dumps(result['metrics'], indent=2))
    if action != 'gate':
        catalogue(cases, rows, target / 'failures.csv')
    if action == 'gate':
        baseline = json.loads((folder / 'reference.json').read_text())
        require(result['commit'] == revision() and len({r['run'] for r in baseline}) == len(baseline)
                and all(r['suite'] == suite and r['commit'] == baseline[0]['commit']
                        and r['settings'] == result['settings'] and r['run'] != args[0] for r in baseline),
                'Incompatible or reused reference run.')
        previous = read(baseline[0]['run'])[1]
        catalogue(cases, rows, target / 'failures.csv', previous)
        limits, failures = compare([r['metrics'] for r in baseline], result['metrics'])
        print(json.dumps(dict(reference=baseline[0]['commit'], limits=limits), indent=2))
        require(not failures, 'Gate failed. ' + ' | '.join(failures))
        print('Private 30-case gate passed for', result['commit'], 'run', args[0])


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError) as exc:
        raise SystemExit('V6.2 check blocked. ' + str(exc)) from exc
