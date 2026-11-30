
import sys
p = sys.argv[1]
L = open(p, encoding='utf-8').read().split('\n')
i = next(i for i,l in enumerate(L) if 'DARWINBOOT: inputs validated; exiting boot services' in l)
ins = [
'',
'  // V12: colour-coded verdict of the pre-EBS kernel-byte readback.',
'  // Left block = entry word, right block = cave word. Green = expected, red = mismatch.',
'  // Paint below the top green/blue bands so those handoff markers stay visible.',
'  {',
'    EFI_GRAPHICS_OUTPUT_PROTOCOL *Gop2;',
'    UINT64 V[6];',
'    UINT32 EntryWord, CaveWord, *Fb;',
'    UINTN RowB, W, H, Y0, xx, yy;',
'    UINT64 EntryPa = Address + Kernel.Entry - Kernel.Base;',
'    EntryWord = ReadUnaligned32 ((CONST UINT32 *)(UINTN)EntryPa);',
'    CaveWord  = ReadUnaligned32 ((CONST UINT32 *)(UINTN)(EntryPa + 0x78));',
'    if (!EFI_ERROR (gBS->LocateProtocol (&gEfiGraphicsOutputProtocolGuid, NULL, (VOID **)&Gop2)) &&',
'        !EFI_ERROR (DarwinBootVideoFromGop (Gop2, V))) {',
'      Fb = (UINT32 *)(UINTN)V[0];',
'      RowB = V[2] / 4;',
'      W = V[3] / 2; H = V[4] / 8; Y0 = V[4] / 2;',
'      // left block: entry word',
'      for (yy = 0; yy < H; yy++)',
'        for (xx = 0; xx < W; xx++)',
'          Fb[(Y0 + yy) * RowB + xx] = (EntryWord == 0x1400001e) ? 0xFF00FF00 : 0xFFFF0000;',
'      // right block: cave word',
'      for (yy = 0; yy < H; yy++)',
'        for (xx = 0; xx < W; xx++)',
'          Fb[(Y0 + yy) * RowB + (W + xx)] = (CaveWord == 0xf9401401) ? 0xFF00FF00 : 0xFFFF0000;',
'      gBS->Stall (1000000);',
'    }',
'  }',
]
L[i+1:i+1] = ins
open(p,'w',encoding='utf-8').write('\n'.join(L))
print('V12 colour verdict inserted')
