#!/usr/bin/env python3
"""
Open-Source 3D Print Cost & Pricing CLI Calculator (FDM, Resin SLA/MSLA & Etsy Fees)
Zero external dependencies (Python 3.9+ stdlib only).

Interactive web version (drag-and-drop STL/3MF/G-code + client PDF quotes):
https://3dprintpricingcalc.com/
"""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path


def parse_slicer_file(file_path: str) -> tuple[float, float]:
    """Extract total filament weight (grams) and print duration (hours) from .gcode or sliced .3mf."""
    p = Path(file_path)
    if not p.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    grams = 0.0
    hours = 0.0
    suffix = p.suffix.lower()

    if suffix == ".3mf":
        with zipfile.ZipFile(p, "r") as zf:
            names = zf.namelist()
            slice_cfg = next((n for n in names if n.lower().endswith("slice_info.config")), None)
            if slice_cfg:
                xml = zf.read(slice_cfg).decode("utf-8", errors="replace")
                pred_m = re.search(r'key=["\']prediction["\']\s+value=["\']([\d.]+)["\']', xml, re.I)
                weight_m = re.search(r'key=["\']weight["\']\s+value=["\']([\d.]+)["\']', xml, re.I)
                if pred_m:
                    hours = float(pred_m.group(1)) / 3600.0
                if weight_m:
                    grams = float(weight_m.group(1))
                if grams <= 0:
                    used = re.findall(r'used_g=["\']([\d.]+)["\']', xml, re.I)
                    grams = sum(float(x) for x in used)
            else:
                gcode_entry = next((n for n in names if n.lower().endswith(".gcode")), None)
                if gcode_entry:
                    txt = zf.read(gcode_entry).decode("utf-8", errors="replace")
                    grams, hours = _parse_gcode_text(txt)
    elif suffix in (".gcode", ".gco"):
        txt = p.read_text(encoding="utf-8", errors="replace")
        grams, hours = _parse_gcode_text(txt)
    else:
        raise ValueError("CLI parser supports sliced .3mf (.gcode.3mf) and .gcode files.")

    return grams, hours


def _parse_gcode_text(txt: str) -> tuple[float, float]:
    grams = 0.0
    g_m = (
        re.search(r";\s*(?:total\s+)?filament\s+(?:used|weight)\s*\[g\]\s*[:=]\s*([^\r\n]+)", txt, re.I)
        or re.search(r";\s*filament_weight\s*[:=]\s*([^\r\n]+)", txt, re.I)
    )
    if g_m:
        grams = sum(float(n) for n in re.findall(r"[\d.]+", g_m.group(1)))

    hours = 0.0
    t_m = re.search(
        r";\s*(?:estimated\s+printing\s+time|model\s+printing\s+time)[^=:]*[:=]\s*"
        r"(?:(\d+)d\s*)?(?:(\d+)h\s*)?(?:(\d+)m\s*)?(?:(\d+)s)?",
        txt,
        re.I,
    )
    if t_m and any(t_m.groups()):
        d, h, m, s = (int(x or 0) for x in t_m.groups())
        hours = d * 24 + h + m / 60.0 + s / 3600.0
    else:
        cura_t = re.search(r";\s*TIME\s*:\s*(\d+)", txt, re.I)
        if cura_t:
            hours = int(cura_t.group(1)) / 3600.0
    return grams, hours


def cmd_fdm(args: argparse.Namespace) -> None:
    grams = args.grams
    hours = args.hours
    if args.file:
        f_g, f_h = parse_slicer_file(args.file)
        if f_g > 0:
            grams = f_g
        if f_h > 0:
            hours = f_h
        print(f"Parsed {args.file}: weight={grams:.1f}g, duration={hours:.2f}h")

    eff_g = grams * (1.0 + args.waste / 100.0)
    c_mat = eff_g * (args.spool / args.spool_weight)
    kwh = (args.watts / 1000.0) * hours
    c_elec = kwh * args.kwh
    c_mach = ((args.printer_cost / args.lifespan) + args.maint) * hours
    sub_print = c_mat + c_elec + c_mach
    f = min(max(args.fail / 100.0, 0.0), 0.5)
    c_fail = sub_print * (f / (1.0 - f))
    c_labor = (args.labor_mins / 60.0) * args.labor_rate
    true_cost = sub_print + c_fail + args.pack + args.ship + c_labor

    fee_r = args.channel_pct / 100.0
    quote = (true_cost * args.markup + args.channel_fixed) / max(0.05, 1.0 - fee_r)
    c_fee = quote * fee_r + args.channel_fixed
    net_profit = quote - true_cost - c_fee
    margin = (net_profit / quote * 100.0) if quote > 0 else 0.0
    tax_total = quote * (1.0 + args.tax / 100.0)
    cur = args.currency

    print(f"\n--- FDM 3D Print Cost Breakdown ({cur}) ---")
    print(f"Filament + Waste ({eff_g:.1f}g):   {cur}{c_mat:.2f}")
    print(f"Electricity ({kwh:.2f} kWh):       {cur}{c_elec:.2f}")
    print(f"Machine Wear & Maint:       {cur}{c_mach:.2f}")
    print(f"Failure Buffer f/(1-f):     {cur}{c_fail:.2f}")
    print(f"Active Labor ({args.labor_mins:.0f}m):         {cur}{c_labor:.2f}")
    print(f"Hardware/Box + Shipping:    {cur}{args.pack + args.ship:.2f}")
    print(f"True Unit Cost:             {cur}{true_cost:.2f}")
    print(f"Suggested Quote ({args.markup:.1f}x):     {cur}{quote:.2f} (Net Profit {cur}{net_profit:.2f} / {margin:.1f}%)")
    if args.tax > 0:
        print(f"Client Total incl {args.tax:.1f}% tax: {cur}{tax_total:.2f}")


def cmd_resin(args: argparse.Namespace) -> None:
    eff_ml = args.ml * (1.0 + args.vat_waste / 100.0)
    c_resin = eff_ml * (args.bottle_price / args.bottle_ml)
    c_ipa = (args.ipa_ml / 1000.0) * args.ipa_price + args.ppe
    c_wear = (args.fep_cost / args.fep_plates) + (args.lcd_cost / args.lcd_hours) * args.hours
    c_elec = (args.watts / 1000.0) * args.hours * args.kwh
    sub = c_resin + c_wear + c_elec
    f = min(max(args.fail / 100.0, 0.0), 0.5)
    c_fail = sub * (f / (1.0 - f))
    c_labor = (args.labor_mins / 60.0) * args.labor_rate
    plate_cost = sub + c_ipa + c_fail + c_labor
    per_part = plate_cost / max(1, args.parts)
    cur = args.currency

    print(f"\n--- SLA/MSLA Resin Cost Breakdown ({cur}) ---")
    print(f"Resin + Vat Waste ({eff_ml:.1f} mL): {cur}{c_resin:.2f}")
    print(f"IPA Wash + Gloves/PPE:      {cur}{c_ipa:.2f}")
    print(f"FEP Film + Mono LCD Wear:   {cur}{c_wear:.2f}")
    print(f"MSLA Power + Failure Buf:   {cur}{c_elec + c_fail:.2f}")
    print(f"Wash/Cure/Support Labor:    {cur}{c_labor:.2f}")
    print(f"True Plate Cost:            {cur}{plate_cost:.2f}")
    print(f"True Cost / Part ({args.parts} parts): {cur}{per_part:.2f}")
    print(f"Suggested Quote ({args.markup:.1f}x/part): {cur}{per_part * args.markup:.2f}")


def cmd_etsy(args: argparse.Namespace) -> None:
    total_cost = args.cogs + args.pack + args.ship_cost
    fixed_fees = 0.20 + args.pay_fixed
    m = min(max(args.target_margin / 100.0, 0.05), 0.75)
    cur = args.currency

    print(f"\n--- Etsy 3D Print Reverse-Margin Pricing ({cur}, Target Net Margin {args.target_margin:.0f}%) ---")
    print(f"Total Seller Cost (COGS + Box + Shipping Label): {cur}{total_cost:.2f}\n")
    print(f"{'Attribution Tier':<28} {'Break-Even':>12} {'Target Price':>14} {'Est. Fees':>12} {'Net Profit':>12}")
    for label, ads_pct in [("Organic (0% Offsite Ads)", 0.0), ("Offsite Ads 12% (>$10k/yr)", 12.0), ("Offsite Ads 15% (<$10k/yr)", 15.0)]:
        r = (6.5 + args.pay_pct + ads_pct) / 100.0
        be = (total_cost + fixed_fees) / max(0.05, 1.0 - r) - args.ship_charged
        price = (total_cost + fixed_fees) / max(0.05, 1.0 - r - m) - args.ship_charged
        rev = price + args.ship_charged
        fees = fixed_fees + rev * r
        prof = rev - total_cost - fees
        print(f"{label:<28} {cur}{be:>11.2f} {cur}{price:>13.2f} {cur}{fees:>11.2f} {cur}{prof:>11.2f}")


def main() -> int:
    p = argparse.ArgumentParser(description="3D Print Cost & Pricing Calculator CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_fdm = sub.add_parser("fdm", help="Calculate FDM 3D print cost & retail quote")
    p_fdm.add_argument("--file", help="Optional sliced .gcode.3mf or .gcode file")
    p_fdm.add_argument("--grams", type=float, default=68.0)
    p_fdm.add_argument("--hours", type=float, default=3.2)
    p_fdm.add_argument("--spool", type=float, default=22.0)
    p_fdm.add_argument("--spool-weight", type=float, default=1000.0)
    p_fdm.add_argument("--waste", type=float, default=8.0)
    p_fdm.add_argument("--watts", type=float, default=110.0)
    p_fdm.add_argument("--kwh", type=float, default=0.16)
    p_fdm.add_argument("--printer-cost", type=float, default=699.0)
    p_fdm.add_argument("--lifespan", type=float, default=3000.0)
    p_fdm.add_argument("--maint", type=float, default=0.15)
    p_fdm.add_argument("--fail", type=float, default=5.0)
    p_fdm.add_argument("--labor-mins", type=float, default=10.0)
    p_fdm.add_argument("--labor-rate", type=float, default=20.0)
    p_fdm.add_argument("--pack", type=float, default=0.60)
    p_fdm.add_argument("--ship", type=float, default=0.0)
    p_fdm.add_argument("--markup", type=float, default=2.5)
    p_fdm.add_argument("--channel-pct", type=float, default=0.0)
    p_fdm.add_argument("--channel-fixed", type=float, default=0.0)
    p_fdm.add_argument("--tax", type=float, default=0.0)
    p_fdm.add_argument("--currency", default="$")
    p_fdm.set_defaults(func=cmd_fdm)

    p_res = sub.add_parser("resin", help="Calculate SLA/MSLA resin print cost per part")
    p_res.add_argument("--ml", type=float, default=65.0)
    p_res.add_argument("--hours", type=float, default=4.5)
    p_res.add_argument("--bottle-price", type=float, default=32.0)
    p_res.add_argument("--bottle-ml", type=float, default=1000.0, help="Use 909 for 1 kg bottles")
    p_res.add_argument("--vat-waste", type=float, default=8.0)
    p_res.add_argument("--ipa-ml", type=float, default=40.0)
    p_res.add_argument("--ipa-price", type=float, default=9.0)
    p_res.add_argument("--ppe", type=float, default=0.45)
    p_res.add_argument("--fep-cost", type=float, default=8.0)
    p_res.add_argument("--fep-plates", type=float, default=45.0)
    p_res.add_argument("--lcd-cost", type=float, default=95.0)
    p_res.add_argument("--lcd-hours", type=float, default=2000.0)
    p_res.add_argument("--watts", type=float, default=60.0)
    p_res.add_argument("--kwh", type=float, default=0.16)
    p_res.add_argument("--fail", type=float, default=8.0)
    p_res.add_argument("--labor-mins", type=float, default=15.0)
    p_res.add_argument("--labor-rate", type=float, default=20.0)
    p_res.add_argument("--parts", type=int, default=1)
    p_res.add_argument("--markup", type=float, default=2.5)
    p_res.add_argument("--currency", default="$")
    p_res.set_defaults(func=cmd_resin)

    p_etsy = sub.add_parser("etsy", help="Calculate Etsy reverse-margin 3D print prices")
    p_etsy.add_argument("--cogs", type=float, default=4.90)
    p_etsy.add_argument("--pack", type=float, default=0.85)
    p_etsy.add_argument("--ship-cost", type=float, default=4.65)
    p_etsy.add_argument("--ship-charged", type=float, default=0.0)
    p_etsy.add_argument("--pay-pct", type=float, default=3.0)
    p_etsy.add_argument("--pay-fixed", type=float, default=0.25)
    p_etsy.add_argument("--target-margin", type=float, default=35.0)
    p_etsy.add_argument("--currency", default="$")
    p_etsy.set_defaults(func=cmd_etsy)

    args = p.parse_args()
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
