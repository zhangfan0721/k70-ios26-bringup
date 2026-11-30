
import sys
p = sys.argv[1]
L = open(p, encoding='utf-8').read().split('\n')
i = next(i for i,l in enumerate(L) if 'DARWINBOOT: inputs validated; exiting boot services' in l)
ins = [
'',
'  // V15: print physical address range support before EBS.',
'  {',
'    UINT64 Mmfr0 = READ_SYSREG (id_aa64mmfr0_el1);',
'    Print (L"V15 PARange=%lu MMFR0=%016lx\\n", Mmfr0 & 0xf, Mmfr0);',
'  }',
]
L[i+1:i+1] = ins
open(p,'w',encoding='utf-8').write('\n'.join(L))
print('V15 PARange print inserted')
