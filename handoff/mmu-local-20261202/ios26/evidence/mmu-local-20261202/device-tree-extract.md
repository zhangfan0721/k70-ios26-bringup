# Live device-tree declaration excerpt (read-only, 2026-12-02)

Full device FDT is retained only locally; it contains unrelated identifiers. These declarations are not register measurements.

```dts
psci { compatible = "arm,psci-1.0"; method = "smc"; };
timer { compatible = "arm,armv8-timer"; clock-frequency = <0x124f800>; };
```

Original local DTB SHA256: `53611cfeb995e70b88b97a73838c626c62e5981862cca3361cb8d2bbfd2c21aa`.
