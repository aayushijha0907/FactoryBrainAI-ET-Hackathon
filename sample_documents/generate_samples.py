"""Generate sample industrial PDFs for FactoryBrain AI local testing."""

from __future__ import annotations

from pathlib import Path

SAMPLES: dict[str, str] = {
    "pump_manual.pdf": """CENTRIFUGAL PUMP MODEL CP-402 - OPERATIONS & MAINTENANCE MANUAL
Asset ID: PUMP-CP-402 | Manufacturer: BharatFluid Systems

1. Operating Envelope
- Flow rate: 120 - 180 m3/h
- Discharge pressure: 4.5 - 6.8 bar (max trip 7.5 bar)
- Fluid temperature: up to 95 C
- Bearing housing vibration alarm: 4.5 mm/s RMS | trip: 7.1 mm/s RMS

2. Mechanical Seal & Bearing Care
- Inspect cartridge seal flush line every 500 operating hours.
- Regrease drive-end and non-drive-end bearings every 2,000 hours with NLGI Grade 2 lithium complex grease.
- Check laser shaft alignment after any coupling or motor service (tolerance <= 0.05 mm).

3. Troubleshooting High Vibration
- Cavitation: suction strainer clogged or NPSHa too low -> clean Y-strainer, verify tank level.
- Misalignment: re-align motor/pump coupling and re-torque baseplate anchor bolts.
- Seal leakage: verify flush pressure is at least 1.0 bar above stuffing-box pressure.
""",
    "inspection_report.pdf": """PERIODIC MECHANICAL INSPECTION REPORT
Report ID: IR-2026-114 | Asset ID: PUMP-CP-402 | Inspector: R. Kulkarni

Findings:
- Drive-end bearing vibration measured at 5.2 mm/s RMS (above 4.5 mm/s alarm threshold; below 7.1 mm/s trip).
- Minor weeping observed at mechanical seal gland (~3 drops/min).
- Suction pressure gauge calibration certificate expired 45 days ago.

Recommendations:
- Schedule coupling alignment check and bearing end-play measurement within 7 days.
- Recalibrate suction pressure transmitter PT-402A before next audit.
- Attach updated LOTO permit before opening discharge isolation valve.
""",
    "safety_sop.pdf": """STANDARD OPERATING PROCEDURE: SOP-LOTO-019
Title: Lockout / Tagout & Pump Isolation for Maintenance

1. Mandatory PPE
- Safety glasses/goggles, chemical-resistant gloves, steel-toe footwear, hearing protection near running units.

2. Isolation Sequence
- Notify shift supervisor and update permit-to-work log.
- Stop pump via MCC breaker; apply personal padlock and danger tag (LOTO).
- Close suction and discharge isolation valves; bleed residual pressure to zero; verify zero energy.

3. Compliance Requirements
- Retain signed LOTO checklist and calibration logs for at least 3 years for EHS audits.
""",
}


def main() -> None:
    out_dir = Path(__file__).resolve().parent
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas

        for filename, content in SAMPLES.items():
            path = out_dir / filename
            c = canvas.Canvas(str(path), pagesize=letter)
            text_obj = c.beginText(48, 740)
            text_obj.setFont("Helvetica", 10)
            for line in content.splitlines():
                text_obj.textLine(line)
            c.drawText(text_obj)
            c.save()
        print("Generated PDFs using reportlab.")
    except ImportError:
        # Fallback text companions if reportlab isn't installed in dev environment
        for filename, content in SAMPLES.items():
            txt_path = out_dir / f"{Path(filename).stem}.txt"
            txt_path.write_text(content.strip() + "\n", encoding="utf-8")
        print("reportlab not installed; wrote .txt companions in sample_documents/.")


if __name__ == "__main__":
    main()
