"""Small offline acceptance oracle for the plan's one-object trace profile."""
import json, sys
from pathlib import Path

def check(rows):
    if not rows:
        raise ValueError('empty trace')
    cfg=rows[0]
    if cfg['event']!='plan' or not cfg['readers'] or not 1<=cfg['blocks']<=3815:
        raise ValueError('invalid plan')
    req=set(cfg['readers'])
    if len(req)!=len(cfg['readers']):
        raise ValueError('duplicate reader')
    seen={}
    last={}
    retained=set()
    receipts=set()
    terminal=False
    errors=[]
    for line,e in enumerate(rows[1:],2):
        def fail(reason):
            errors.append(f'line {line}: {reason}')
        if terminal:
            fail('event after terminal')
        node=e['node']
        k=e['event']
        if (e['run'],e['obj'])!=(cfg['run'],cfg['obj']):
            fail('wrong run or object')
        key=node,e['boot']
        seq,t=last.get(key,(0,-1))
        if e['seq']!=seq+1 or e['mono_ms']<t:
            fail('sequence gap or local time regression')
        last[key]=e['seq'],e['mono_ms']
        if k in ('stored','lost','commit_tx'):
            i=e['idx']
            if type(i)!=int or not 0<=i<cfg['blocks']:
                fail('index out of range')
            if k=='stored': retained.add((node,i))
            if k=='lost': retained.discard((node,i))
            if k=='commit_tx' and (node,i) not in retained:
                fail('COMMIT before durable storage')
        elif k=='complete':
            if node not in req or not all((node,i) in retained for i in range(cfg['blocks'])):
                fail('incomplete reader')
            if e['integrity_ok'] is not True:
                fail('failed integrity check')
            seen[node]=e['receipt_id']
        elif k=='receipt_verified':
            if node!=cfg['source'] or e['reader'] not in req or not e['receipt_id'] or seen.get(e['reader'])!=e['receipt_id'] or e['signature_ok'] is not True:
                fail('unmatched receipt')
            else:
                receipts.add(e['reader'])
        elif k=='success':
            if node!=cfg['source'] or receipts!=req:
                fail('premature success')
            terminal=True
        elif k not in ('disconnect','reopen','resume','request'):
            fail('unknown event')
    if not terminal:errors.append('missing success')
    return errors

if __name__=='__main__':
    try:
        problems=check([json.loads(s) for s in Path(sys.argv[1]).read_text().splitlines() if s.strip()])
    except (ValueError,TypeError,KeyError,OSError,IndexError) as err:
        problems=[str(err)]
    print('\n'.join(problems) if problems else 'PASS')
    sys.exit(int(bool(problems)))
