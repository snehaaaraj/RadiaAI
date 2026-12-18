import json, glob, re, sys
# usage: join.py <prefix> <out> ; joins tool-result files whose text is "<prefix><n>:<payload>"
pre = sys.argv[1]; parts = {}
for f in glob.glob('/tmp/claude-tool-results/*/*.txt'):
    try:
        t = json.load(open(f))[0]['text']
    except Exception:
        continue
    t = t.split('\n\n(captured')[0]
    if t.startswith('"'):
        try:
            t = json.loads(t)
        except Exception:
            continue
    m = re.match(re.escape(pre) + r'(\d+):', t)
    if m:
        parts[int(m.group(1))] = t[m.end():].split('#')[0].split('\n')[0]
print(sorted(parts))
open(sys.argv[2], 'w').write(''.join(parts[i] for i in sorted(parts)))
