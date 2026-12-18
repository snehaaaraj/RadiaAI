import re, json, subprocess, sys
pdf = sys.argv[1]; dst = sys.argv[2]
n = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout).group(1))
defs, cur = {}, None
def hdr(l):
    m = re.match(r'^(\d{4}) (\S.*)$', l)
    return m if m and m.group(2) != m.group(2).upper() and not m.group(2).rstrip().endswith((',', '.')) and m.group(2)[0].isupper() else None
for p in range(1, n + 1):
    t = subprocess.run(['pdftotext', '-f', str(p), '-l', str(p), pdf, '-'], capture_output=True, text=True).stdout
    prev_blank = True
    for ln in t.splitlines():
        l = ln.strip()
        if not l:
            prev_blank = True
            if cur and defs[cur]['lines']: defs[cur]['done'] = True
            continue
        if re.match(r'^\d{1,2} - [A-Z]', l): cur = None; prev_blank = True; continue
        m = hdr(l)
        if m and prev_blank:
            cur = m.group(1); defs[cur] = {'title': m.group(2).strip(), 'lines': [], 'page': p}; prev_blank = False; continue
        prev_blank = False
        if re.fullmatch(r'\d{1,3}', l): continue
        if cur and (not defs[cur].get('done') or defs[cur].get('pb')): defs[cur]['lines'].append(l); defs[cur]['pb'] = False
    if cur and cur in defs: defs[cur]['pb'] = True; defs[cur]['done'] = False
out = {k: {'title': v['title'], 'def': ' '.join(v['lines']), 'page': v['page']} for k, v in defs.items()}
json.dump(out, open(dst, 'w'), indent=0)
print(len(out))
