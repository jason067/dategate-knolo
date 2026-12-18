"""Build and verify a public synthetic DateGate Knowledge Image locally."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from queue import Queue
from threading import Thread

ROOT = Path(__file__).resolve().parent
QUERIES = {
    'DG-02': 'documented source contract MDY DMY Gregorian',
    'DG-03': 'ambiguous date without a source contract',
    'DG-07': 'contract conflict unexpected source schema drift',
}

def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tools', type=Path, default=ROOT/'node_modules'/'@knolo')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--use-shipped-pack', action='store_true')
    args = parser.parse_args()
    tools = args.tools.resolve()
    out = args.out.resolve()
    if out.exists():
        parser.error('--out must be a new directory')
    bins = {name: tools/name/'bin'/binary for name,binary in (
        ('cli','knolo.mjs'),('box','knolo-box.mjs'),('mcp','knolo-mcp.mjs'))}
    with tempfile.TemporaryDirectory(prefix='dategate-') as tmp:
        tmp = Path(tmp)
        env = {k:v for k,v in os.environ.items() if not k.startswith(('KNOLO_', 'GROK_'))}
        env.update(HOME=str(tmp), USERPROFILE=str(tmp))
        def run(name, *argv, check=True):
            return subprocess.run(['node',str(bins[name]),*map(str,argv)], cwd=tmp,
                                  env=env,capture_output=True,text=True,check=check,timeout=60)
        out.mkdir(parents=True)
        image = out/'skills.v5'
        policy = out/'policy.json'
        if args.use_shipped_pack:
            image.write_bytes((ROOT/'proof'/'skills.v5').read_bytes())
            policy.write_bytes((ROOT/'proof'/'policy.json').read_bytes())
        else:
            skills, managed = tmp/'skills', tmp/'managed'
            managed.mkdir()
            source = (ROOT/'pack'/'policy.md').read_text(encoding='utf-8')
            for section in re.split(r'(?m)(?=^## DG-)', source)[1:]:
                rule_id = section[3:8]
                folder = skills/rule_id.lower()
                folder.mkdir(parents=True)
                (folder/'SKILL.md').write_text(section,encoding='utf-8')
            config = tmp/'box.json'
            run('box','init','--config',config,'--skills',skills,
                '--managed-skills',managed,'--agent','dategate-builder')
            run('box','build','--config',config)
            box = tmp/'.knolo'/'box'
            image.write_bytes((box/'skills.v5').read_bytes())
            policy.write_bytes((box/'policy.json').read_bytes())
        run('cli','verify',image)
        digest = sha256(image.read_bytes()).hexdigest()
        audit = tmp/'audit'
        audit.mkdir()
        mount = tmp/'mcp.json'
        run('cli','mount','add','sha256:'+digest,'--path',image,'--policy',
            policy,'--config',mount,'--id','skills','--agent','dategate-reviewer','--audit-dir',audit)
        ids = {}
        with tempfile.TemporaryFile() as errors:
            child = subprocess.Popen(['node',str(bins['mcp']),'--config',str(mount)],cwd=tmp,
                                     env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                     stderr=errors,text=True,encoding='utf-8')
            def send(method, msg_id=None, **params):
                m = dict(jsonrpc='2.0', method=method, params=params)
                if msg_id is not None:
                    m['id'] = msg_id
                child.stdin.write(json.dumps(m)+'\n')
                child.stdin.flush()
            lines = Queue()
            def read_lines():
                try:
                    for line in child.stdout:
                        lines.put(line)
                finally:
                    lines.put(None)
            reader = Thread(target=read_lines, daemon=True)
            reader.start()
            def recv(msg_id):
                for _ in range(100):
                    line = lines.get(timeout=30)
                    if line is None:
                        errors.seek(0)
                        raise RuntimeError(errors.read().decode(errors='replace'))
                    m = json.loads(line)
                    if m.get('id') == msg_id:
                        if 'error' in m or m['result'].get('isError'):
                            raise RuntimeError(m)
                        return m['result']
                raise RuntimeError('MCP response missing')
            try:
                send('initialize',1,protocolVersion='2025-11-25',capabilities={},
                     clientInfo=dict(name='dategate-replay',version='1.0.0'))
                recv(1)
                send('notifications/initialized')
                for i,(rule,query) in enumerate(QUERIES.items(),2):
                    send('tools/call',i,name='knolo_search',arguments=dict(query=query,imageIds=['skills']))
                    response = recv(i)['structuredContent']
                    if not response['hits'] or rule not in response['hits'][0]['excerpt']:
                        raise RuntimeError(f'Top hit for {rule} is unexpected: {response["hits"]}')
                    ids[rule] = response['receipts'][0]['receiptId']
            finally:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
                child.stdin.close()
                reader.join(timeout=5)
                child.stdout.close()
        collected = {}
        for rule, rid in ids.items():
            bundle = out/f'{rule}.receipt.json'
            run('cli','receipt','export',rid,'--config',mount,'--out',bundle,'--redact')
            verify = json.loads(run('cli','receipt','verify',bundle,'--pack',image).stdout)
            cite = json.loads(run('cli','receipt','cite',bundle,'--pack',image).stdout)
            assert verify.get('ok') is True and verify['byteSha256'] == digest
            collected[rule] = dict(query=QUERIES[rule],verify=verify,cite=cite)
        bad = tmp/'tampered.v5'
        data = bytearray(image.read_bytes())
        data[len(data)//2] ^= 1
        bad.write_bytes(data)
        result = run('cli','receipt','verify',out/'DG-03.receipt.json','--pack',bad,check=False)
        assert result.returncode != 0
        pin = dict(sha256=digest,stateRoot=collected['DG-03']['verify']['stateRoot'])
        write_json(out/'pin.json',pin)
        write_json(out/'verification.json',dict(pin=pin,queries=collected,tamperedImageRejected=True))
        print(json.dumps(dict(pin=pin,rules=list(collected),tamperedImageRejected=True),indent=2))

if __name__ == '__main__':
    main()
