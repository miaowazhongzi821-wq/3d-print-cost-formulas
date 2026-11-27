# 3D Print Cost & Pricing Calculator Formulas (FDM, Resin & Etsy)

Open-source, zero-dependency shop-floor cost accounting formulas, Python CLI estimator (with local `.3mf` / `.gcode` slicer metadata parsing), and spreadsheet CSV template for 3D print makers, Etsy sellers, and commercial print farms.

> **Prefer an instant browser workbench with drag-and-drop `.STL` / `.3MF` / `.GCODE` parsing and white-label client PDF quotes?**
> Use the free 100% client-side web tools (zero file uploads, no sign-up, supports `$ USD`, `£ GBP`, `€ EUR`, `₹ INR`, `CA$ CAD`, `A$ AUD` + UK VAT / India GST):
> - **[3D Print Pricing Calculator](https://3dprintpricingcalc.com/)** — Full FDM commercial quote workbench (`.STL`, Bambu/Orca `.3MF`, `.GCODE`, batch tiers & client PDF export)
> - **[Resin 3D Print Cost Calculator](https://3dprintpricingcalc.com/resin-3d-print-cost-calculator)** — SLA/MSLA per-mL cost (1 kg = 909 mL, IPA wash, PPE, FEP film & mono LCD wear)
> - **[Etsy 3D Print Pricing Calculator](https://3dprintpricingcalc.com/etsy-3d-print-pricing-calculator)** — Reverse-margin fee gross-up with Free Shipping bake-in & 0% / 12% / 15% Offsite Ads stress test
> - **[3D Print Filament Cost Calculator](https://3dprintpricingcalc.com/filament-cost-calculator)** — Price per gram, cost per meter (1.75 mm / 2.85 mm) & multi-color AMS purge waste
> - **[3D Printer Electricity Cost Calculator](https://3dprintpricingcalc.com/3d-printer-electricity-cost-calculator)** — Bed warm-up peak vs. PID continuous kWh & monthly farm bill

---

## What's Included

- [`print_cost.py`](./print_cost.py) — Zero-dependency Python 3 CLI for FDM quotes, SLA/MSLA resin batch costing, Etsy reverse-margin pricing, and local Bambu Studio / OrcaSlicer `.gcode.3mf` / `.gcode` weight & time extraction.
- [`templates/3d-print-pricing-template.csv`](./templates/3d-print-pricing-template.csv) — Ready-to-import spreadsheet template (Excel / Google Sheets) with live formulas.

---

## Core Formulas

### 1. FDM 5-Pillar True Unit Cost

```text
Filament Cost     = Weight_g * (1 + Waste%) * (Spool_Price / Spool_Weight_g)
Electricity Cost  = (Avg_Watts / 1000) * Print_Hours * kWh_Rate
Machine Overhead  = ((Printer_Price / Lifespan_Hours) + Maint_Per_Hr) * Print_Hours
Failure Buffer    = (Filament + Electricity + Machine) * (f / (1 - f))
Active Labor      = (PostProcess_Mins / 60) * Hourly_Labor_Rate

True_Unit_Cost    = Filament + Electricity + Machine + Failure_Buffer + Hardware_Box_Ship + Active_Labor
```

> Why `f / (1 - f)` instead of `* f`? Because a failed reprint can fail again: a 10% failure rate increases expected print attempts by `0.10 / 0.90 = 11.11%`.

### 2. Marketplace & Etsy Reverse-Margin Gross-Up (Including Offsite Ads)

Marketplace fees (Etsy 6.5% transaction + 3% + $0.25 US payments + $0.20 listing + optional 12%/15% Offsite Ads) apply to the **entire buyer checkout total (item price + buyer-paid shipping)**:

```text
Price_For_Target_Margin = (Total_Seller_Cost + Fixed_Fees) / (1 - Variable_Fee_Rate - Target_Net_Margin)
Break_Even_Price        = (Total_Seller_Cost + Fixed_Fees) / (1 - Variable_Fee_Rate)
```

### 3. SLA / MSLA Resin Cost per Part (Batch Split)

Standard photopolymer resin density averages `1.10 g/mL` (`1 kg bottle ≈ 909 mL`):

```text
Resin_Cost   = Volume_mL * (1 + Vat_Waste%) * (Bottle_Price / Bottle_mL)
Consumables  = (IPA_mL / 1000) * IPA_Price_Per_L + PPE_Per_Plate
Wear_Parts   = (FEP_Price / FEP_Plates) + (Mono_LCD_Price / LCD_Hours) * Print_Hours
Plate_Cost   = (Resin + Wear + Elec) / (1 - Fail_Rate) + Consumables + Wash_Cure_Labor
Cost_Per_Part = Plate_Cost / Parts_On_Build_Plate
```

---

## Quick CLI Usage

```bash
# 1. FDM commercial quote (68g PETG, 3.2 hrs, 2.5x markup, optional 20% UK VAT or 18% India GST)
python print_cost.py fdm --grams 68 --hours 3.2 --spool 22 --kwh 0.16 --markup 2.5 --tax 0

# 2. Extract exact weight & print time directly from a sliced Bambu Studio / OrcaSlicer .gcode.3mf or .gcode file
python print_cost.py fdm --file my_bracket.gcode.3mf --spool 22 --markup 2.5

# 3. SLA / MSLA resin plate (65 mL incl. supports, 6 miniatures batched on one plate)
python print_cost.py resin --ml 65 --hours 4.5 --bottle-price 32 --bottle-ml 1000 --parts 6

# 4. Etsy reverse-margin pricing with 0%, 12%, and 15% Offsite Ads comparison
python print_cost.py etsy --cogs 4.90 --pack 0.85 --ship-cost 4.65 --target-margin 35
```

---

## Regional Reference Baselines (2026)

| Region | Typical 1 kg PLA | Electricity Tariff | Indirect Tax |
| :--- | :--- | :--- | :--- |
| US (`$ USD`) | $18 – $24 | $0.16 / kWh (EIA avg) | State sales tax |
| UK (`£ GBP`) | £15 – £22 | £0.25 / kWh (~25p Ofgem) | 20% VAT |
| India (`₹ INR`) | ₹900 – ₹1,400 | ₹7.50 / kWh (₹6–₹10) | 18% GST |
| EU (`€ EUR`) | €17 – €24 | €0.28 / kWh | 19% – 21% VAT |

---

## License

MIT License — free for personal makers, print farms, and commercial shops.
