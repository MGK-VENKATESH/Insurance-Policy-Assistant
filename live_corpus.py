"""Pin the service to the latest verified release while preserving lab reproducibility."""
import corpus as lab
import json
active=lab.D/'active'
snap=active.read_text().strip() if active.exists() else lab.snap
root=lab.D/snap
policies={r['id']:r for r in json.loads((lab.D/f'manifest-{snap}.json').read_text())}
def load(p):
    if p not in policies:raise KeyError(p)
    if snap==lab.snap:return lab.load(p)
    return json.loads((root/f'{p}.json').read_text())
