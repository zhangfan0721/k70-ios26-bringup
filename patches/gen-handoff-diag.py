
import sys
p = sys.argv[1]
L = open(p, encoding='utf-8').read().split('\n')
i = next(i for i,l in enumerate(L) if 'DARWINBOOT: inputs validated; exiting boot services' in l)
ins = [
'',
'  // V11: prove the kernel bytes really landed where BR x1 will go, before EBS.',
'  // GPT: BR x1 has no write after the green bar, so print the whole values here.',
'  {',
'    UINT64 EntryPa;',
'    EntryPa = Address + Kernel.Entry - Kernel.Base;',
'    Print (L"V11 entry_pa=0x%lx word=0x%lx want 0x1400001e\\n",',
'           EntryPa, (UINT64)ReadUnaligned32 ((CONST UINT32 *)(UINTN)EntryPa));',
'    Print (L"V11 cave_pa =0x%lx word=0x%lx want 0xf9401401\\n",',
'           EntryPa + 0x78, (UINT64)ReadUnaligned32 ((CONST UINT32 *)(UINTN)(EntryPa + 0x78)));',
'    Print (L"V11 window=0x%lx used=0x%lx nseg=%lu video=0x%lx row=%lu h=%lu\\n",',
'           (UINT64)WindowSize, (UINT64)Used, (UINT64)Kernel.Count,',
'           Video[0], Video[2], Video[4]);',
'  }',
]
L[i+1:i+1] = ins
open(p,'w',encoding='utf-8').write('\n'.join(L))
print('V11 handoff diagnostics inserted')
