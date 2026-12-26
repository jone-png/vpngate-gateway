#!/usr/bin/env python3
"""Add the multi-user VLESS/WS listeners to a freshly built gateway.yaml.

Reuses UUIDs and ports from an existing users json so a health-triggered
pool rebuild keeps every subscriber link valid.
"""
import json
import os
import re
import sys
import uuid


def main():
    gateway_path = sys.argv[1] if len(sys.argv) > 1 else 'gateway.yaml'
    users_path = sys.argv[2] if len(sys.argv) > 2 else '/tmp/users.json'
    want = int(os.environ.get('USERS', '4'))

    s = open(gateway_path, encoding='utf-8').read()
    if 'external-controller' not in s:
        s = 'external-controller: 127.0.0.1:9097\nsecret: local\n' + s
    s = re.sub(r'^mixed-port: 7890$', 'mixed-port: 7892', s, count=1, flags=re.M)
    assert 'listeners:' not in s, 'gateway.yaml already has listeners'

    names = []
    in_proxies = False
    for ln in s.splitlines():
        if ln.rstrip() == 'proxies:':
            in_proxies = True
            continue
        if in_proxies:
            if ln and not ln.startswith(' '):
                break
            m = re.match(r'^  - name:\s*(.+)$', ln)
            if m:
                raw = m.group(1).strip()
                try:
                    names.append(json.loads(raw))
                except Exception:
                    names.append(raw.strip('"\''))

    want = min(want, len(names))
    assert want >= 1, 'no JP proxies built'
    groups = [names[i:] + names[:i] for i in range(want)]

    old = {}
    if os.path.exists(users_path):
        try:
            for u in json.load(open(users_path)):
                old[u['id']] = u
        except Exception:
            old = {}

    lines = s.splitlines()
    gstart = next(i for i, l in enumerate(lines) if l.rstrip() == 'proxy-groups:')
    gend = len(lines)
    for j in range(gstart + 1, len(lines)):
        if lines[j] and not lines[j].startswith(' '):
            gend = j
            break
    gblock = []
    for gi, members in enumerate(groups, 1):
        gblock += [
            '  - name: G%d' % gi,
            '    type: url-test',
            '    url: https://www.gstatic.com/generate_204',
            '    interval: 60',
            '    tolerance: 50',
            '    proxies:',
        ]
        for m in members:
            gblock.append('      - %s' % json.dumps(m))
    lines[gend:gend] = gblock
    s = '\n'.join(lines) + '\n'

    users = []
    for i in range(want):
        uid = i + 1
        prev = old.get(uid, {})
        users.append({
            'id': uid,
            'username': 'u%d' % uid,
            'uuid': prev.get('uuid') or str(uuid.uuid4()),
            'port': 10086 + i,
            'node': 'G%d' % uid,
            'members': groups[i],
        })

    block = ['listeners:']
    for u in users:
        block += [
            "  - name: vless-ws-%d" % u['id'],
            "    type: vless",
            "    listen: 127.0.0.1",
            "    port: %d" % u['port'],
            "    users:",
            "      - username: %s" % u['username'],
            "        uuid: %s" % u['uuid'],
            "    ws-path: /vpngate",
            "    decryption: none",
            "    allow-insecure: true",
            "    proxy: %s" % json.dumps(u['node']),
        ]
    open(gateway_path, 'w', encoding='utf-8').write(s.rstrip() + '\n' + '\n'.join(block) + '\n')
    json.dump(users, open(users_path, 'w'))
    print('users=%d' % len(users))
    for u in users:
        print('u%d port=%d node=%s' % (u['id'], u['port'], u['node']))


if __name__ == '__main__':
    main()
