# V99 isolated local handoff

Parent is the remote head inspected before publishing. Root project sources and workflows are preserved.

See [review](ios26/evidence/mmu-local-20261202/REVIEW.md), [manifest](ios26/evidence/mmu-local-20261202/controls/manifest.json) and [project progress](ios26/PROGRESS.md).

Baseline `boot-V87.img` and `boot-V87-k.macho` are intentionally not committed. Copy matching local artifacts into ios26, then run from ios26:

```sh
python3 scripts/prepare-mmu-controls.py
python3 scripts/boot-mmu-control.py V99-off-5s
```

The full offline regression suite additionally expects the original V96/97/98 images, extracted evidence and historical sources retained in the local project. Default boot command is a dry run; --execute performs a single temporary boot only when already in fastboot.
