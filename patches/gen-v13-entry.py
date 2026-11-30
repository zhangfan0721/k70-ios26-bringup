
import sys
p = sys.argv[1]       # target Entry.S in tree
snippet = sys.argv[2] # v13-entry.S.snippet
import hashlib
raw = open(p, encoding='utf-8').read()
L = raw.split('\n')
EXPECT_SHA = '44c05d16af1fbe51cfdcf074ff590ec214dbe3e8efdc4b83a9d06f7e49be44bd'
if hashlib.sha256(raw.encode()).hexdigest() != EXPECT_SHA:
    raise SystemExit('Entry.S sha mismatch (pin changed?) - refusing to patch')
i = next(i for i,l in enumerate(L) if 'ASM_FUNC(DarwinEnter)' in l)
new = open(snippet, encoding='utf-8').read().rstrip('\n').split('\n')
out = L[:i] + new
open(p,'w',encoding='utf-8').write('\n'.join(out)+'\n')
print('V13 Entry.S installed; replaced from line', i+1, 'with', len(new), 'lines')
