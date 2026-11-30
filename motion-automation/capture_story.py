"""Capture decisions through the ordinary HTTP API, using a fresh fictional workspace."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]

def service(db):
    proc = subprocess.Popen([sys.executable, '-m', 'backend.server', '--port', '0', '--db', str(db)],
                            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    ready = proc.stdout.readline().strip()
    if not ready.startswith('Relay Desk listening on '):
        raise RuntimeError(proc.stderr.read()[-1200:])
    return proc, ready.split()[-1]

def stop(proc):
    proc.terminate()
    proc.wait(timeout=5)

def collect():
    with tempfile.TemporaryDirectory() as temp:
        db = Path(temp)/'story.sqlite3'
        proc, base = service(db)
        def request(method, path, data=None):
            req = Request(base+'/api/tickets'+path, method=method, headers={'Content-Type':'application/json'},
                          data=None if data is None else json.dumps(data).encode())
            with urlopen(req, timeout=10) as res:
                return json.load(res)
        def wf():
            return request('GET','/TK-1042/workflow')['workflow']
        def patch(**fields):
            old = request('GET','/TK-1042')['ticket']
            return request('PATCH','/TK-1042',{'version':old['version'],**fields})['ticket']
        try:
            inbox = request('GET','')['tickets']
            ticket = request('GET','/TK-1042')['ticket']
            first = wf()
            assert first['latest']['classification']['intent']=='billing'
            assert {'policy','billing_fact'} <= {e['kind'] for e in first['latest']['evidence']}
            assert first['latest']['draft'] and first['latest']['recommendation']['evidenceIds']
            version = first['ticketVersion']
            approval={'ticketVersion':version,'sequence':first['latest']['sequence'],'decision':'approved',
                      'note':'Checked the ledger against the billing policy.'}
            reviewed=request('POST','/TK-1042/workflow/review',approval)['workflow']
            assert reviewed['latest']['review']['status']=='approved'
            retried=request('POST','/TK-1042/workflow/review',approval)['workflow']
            assert reviewed==retried
            assert [(t['kind'],t['status']) for t in reviewed['tasks']]==[('handoff','open')]
            simulation=request('POST','/TK-1042/workflow/simulate',
                               {'ticketVersion':version,'policy':'strict_billing_review'})['simulation']
            assert 'outcome' in simulation['changes']
            assert simulation['baseline']['recommendation']['outcome']!=simulation['candidate']['recommendation']['outcome']
            assert wf()==reviewed
            assigned=first['latest']['recommendation']['owner']
            if assigned:patch(owner=assigned)
            patch(status='In progress')
            patch(status='Resolved')
            closed=wf()
            assert closed['latest']['event']=='ticket_resolved'
            assert closed['tasks'][0]['status']=='archived'
            assert closed['history'][-1]['review']['status']=='approved'
            patch(status='Open')
            reopened=wf()
            assert reopened['latest']['event']=='ticket_reopened'
            new=request('POST','',{'title':'I was billed twice','customer':'Sam',
                'message':'I see two charges on my invoice. Please check INV-DEMO-1042.'})['ticket']
            newWorkflow=request('GET','/'+new['id']+'/workflow')['workflow']
            assert newWorkflow['latest']['event']=='ticket_created'
            rejected=request('POST','/'+new['id']+'/workflow/review',{'ticketVersion':new['version'],
                'sequence':newWorkflow['latest']['sequence'],'decision':'rejected','note':'Collect more evidence.'})['workflow']
            assert rejected['latest']['review']['status']=='rejected'
            try:request('POST','/TK-1042/workflow/review',approval)
            except HTTPError as e:assert e.code==409
            else:raise AssertionError('Old approval accepted')
        finally:stop(proc)
        proc,base=service(db)
        try:assert wf()==reopened
        finally:stop(proc)
        return dict(inbox=inbox,ticket=ticket,workflow=first,reviewed=reviewed,simulation=simulation,closed=closed)

if __name__=='__main__':
    data=collect()
    output=Path(__file__).with_name('story-data.js')
    display = json.dumps(data, indent=2, ensure_ascii=False)
    for original, label in [('Synthetic billing ledger', 'Billing ledger'), ('The synthetic ledger', 'The ledger'),
                            ('INV-DEMO-', 'INV-'), ('PAY-DEMO-', 'PAY-')]:
        display = display.replace(original, label)
    output.write_text('window.STORY = '+display+';\n')
    print('PASS automatic intake, evidence, review/retry, policy comparison, lifecycle, rejection, stale review, restart')
