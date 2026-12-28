from pathlib import Path
import json
D=Path('data')
snap=(D/'snapshot').read_text()
policies={r['id']:r for r in json.loads((D/f'manifest-{snap}.json').read_text())}
subset=[next(p for p in policies if p.startswith(x)) for x in '06ce 23c7 2a81 607d 6e91 73b5 a75b d3fd df24 e6c4'.split()]
def load(p):return json.loads((D/'processed'/f'{p}.json').read_text())
def write(path,items):Path(path).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in items))
def read(path):return [json.loads(line) for line in Path(path).read_text().splitlines()]

