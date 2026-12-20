"""Summarize earlier windows for prespecified cash ETF controls and create a clean-run audit."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import zipfile

from cash_etf import Rule, load, simulate
from curve_cfd import ROOT, hash_file, write_json


def extra_windows():
    data = load()
    windows = [('2006-01-01','2013-01-01'),('2013-01-01','2020-01-01'),('2006-01-01','2020-01-01'),('2006-01-01','2026-12-19')]
    rows = []
    definitions = [Rule('hold',200,False,.30,.60),Rule('trend',200,False,.30,.60),Rule('trend',126,True,.20,.80)]
    for item in definitions:
        rows.append(dict(rule=vars(item),results=[simulate(data,item,start,end) for start,end in windows]))
    write_json('ETF long comparison.json',dict(windows=windows,rows=rows))


def verify(archive):
    audit = Path(tempfile.mkdtemp(prefix='Yoogi replay ', dir=archive.parent))
    outputs = ('CFD verification.json','CFD locked equity.csv','VX verification.json','VX locked equity.csv',
               'ETF verification.json','ETF locked equity.csv','ETF locked trades.csv','ETF long comparison.json',
               'QLD verification.json','QLD locked equity.csv')
    with zipfile.ZipFile(archive) as packaged:
        expected = json.loads(packaged.read('SHA256.json'))
        test_input = set(expected)-set(outputs)
        for relative in sorted(test_input):
            if relative.endswith(('.json','.csv','.py')) and not relative.startswith('results/'):
                path = (audit/relative).resolve()
                if not path.is_relative_to(audit):
                    raise ValueError(f'Archive member left its workspace: {relative}')
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(packaged.read(relative))
    for relative in test_input:
        native = audit/relative
        if native.is_file() and hash_file(native) != expected[relative]:
            raise ValueError(f'Input hash mismatch: {relative}')
    for script in ('curve_cfd.py','curve_futures.py','cash_etf.py','geared_etf.py'):
        for stage in ('select','verify'):
            subprocess.run([sys.executable, str(audit/script), stage], check=True,cwd=audit)
    subprocess.run([sys.executable, str(audit/'replay_checks.py')],check=True,cwd=audit)
    checks = {}
    for relative in outputs:
        actual = hash_file(audit/relative)
        baseline = expected[f'results/{relative}']
        checks[relative] = dict(actual=actual,expected=baseline,matched=actual==baseline)
    write_json('Fresh replay audit.json',dict(checks=checks,working_directory=str(audit)))
    if not all(v['matched'] for v in checks.values()):
        raise ValueError('Fresh reproduction produced a different result')
    print(f'Reproduced {len(outputs)} output files byte for byte in {audit}')


if __name__=='__main__':
    if len(sys.argv)==1:
        extra_windows()
    else:
        verify(Path(sys.argv[1]).resolve())
