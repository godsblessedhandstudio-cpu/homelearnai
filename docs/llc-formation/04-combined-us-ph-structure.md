# 04 — Combining the U.S. LLC + Philippine Entity

You picked **both** jurisdictions. Here's how to wire them together cleanly, and — importantly —
**when** to actually do it.

---

## When to form the PH entity (don't rush it)

| Stage | What you need | Entity? |
|-------|---------------|---------|
| Building MVP, selling to US customers, contracting a PH developer/VA | US LLC only; pay PH contractors as vendors | **US LLC only** |
| Hiring PH employees (payroll, SSS/PhilHealth) | A PH employer of record OR your own PH entity | PH entity **or** an EOR service |
| Hosting EMR data inside PH / selling to PH hospitals | Local presence, NPC registration, possibly capital rule | **PH entity required** |

> **Cheapest path to "have a PH team" without forming yet:** use an **Employer of Record (EOR)** or
> pay developers as independent contractors. Form the OPC only when local data residency or local
> sales force you to.

---

## Recommended structure (parent / subsidiary)

```
            YOU (single owner)
                  │  owns 100%
                  ▼
   ┌─────────────────────────────┐
   │  God's Blessed Hand          │   U.S. LLC (Wyoming or home state)
   │  Holdings LLC  (US)          │   • Owns the IP / brand
   │  • Contracts w/ US customers │   • Receives US revenue
   │  • Books imprint (DBA)       │   • Holds the bank + investor relationship
   └───────────┬─────────────────┘
               │ owns 100% of
               ▼
   ┌─────────────────────────────┐
   │  Blessed Hand Health OPC (PH)│   PH One Person Corporation
   │  • Employs PH dev team        │   • Software/IT, export-oriented
   │  • Hosts the "local" EMR tier │   • Bills the US parent for services
   └─────────────────────────────┘
```

- The **US LLC is the parent** and **single stockholder** of the PH OPC (an OPC can be owned by a
  legal entity? — note: a PH OPC's single stockholder must be a **natural person, trust, or estate**,
  **not** a corporation. So if the *US LLC* is to own the PH company, use an **ordinary domestic
  corporation** with the US LLC as majority stockholder, OR have **you personally** own the OPC and
  contract it to the US LLC. Confirm this with PH counsel — it changes which PH vehicle you use.)

### Two clean variants
1. **You personally own both** (US LLC + PH OPC), and they trade with each other via a services
   agreement. Simplest to register; you manage transfer pricing between them.
2. **US LLC owns a PH *domestic corporation*** (not OPC, since the owner is a company). Better for a
   true parent/subsidiary and future investors; slightly more setup.

> For a solo founder optimizing for speed and low cost: **Variant 1** (own both personally, link by
> contract). Move to Variant 2 when you raise money or scale the PH team.

---

## The contracts that tie them together

1. **Intercompany Services Agreement** — the PH entity provides development/hosting/support to the US
   entity for a fee. This is how money legitimately moves PH↔US and how the PH entity gets revenue.
2. **IP Assignment / IP Holding** — keep the **core IP and trademarks in the US parent.** The PH
   entity develops under a work-for-hire clause that assigns all code/IP to the US parent. Protects
   the asset and keeps valuation in the parent.
3. **Data Processing Agreement** — required between the entities because PHI moves between them
   (HIPAA on the US side, Data Privacy Act on the PH side).

---

## Tax considerations (talk to a cross-border CPA)

- **Transfer pricing:** intercompany charges must be at **arm's length** (a fair market rate), or
  tax authorities can reallocate income. Keep a simple transfer-pricing memo justifying the rate.
- **US–Philippines tax treaty** exists and can reduce withholding on cross-border payments
  (royalties, services). Your CPA files the right forms (e.g., treaty relief, W-8/W-9 equivalents).
- **US reporting of the foreign entity:** if you (a US person) own a foreign corporation, the IRS
  requires **Form 5471** (and possibly **GILTI** inclusion) — this is a real, non-trivial filing.
  **Do not skip it; penalties are steep.** This is the single biggest reason to use a CPA experienced
  in US-owned foreign entities.
- **FBAR / FinCEN 114:** if your PH bank accounts exceed US\$10,000 aggregate at any point, you must
  file an FBAR annually.
- **PH taxes:** the OPC/corp pays PH corporate income tax (with incentives possible if registered as
  an export enterprise with PEZA/BOI), plus local taxes.

---

## Incentives worth investigating in PH
- **PEZA / BOI registration** for export-oriented IT companies can grant **income-tax holidays** and
  duty exemptions. If your PH entity mostly serves the US parent (export of services), you may qualify.
- This can meaningfully lower the effective tax on the PH dev operation.

---

## TL;DR sequencing
1. Form the **US LLC now**, hold IP + brand there.
2. Sell the first products through the US LLC; pay PH talent as contractors/EOR.
3. When local PH data hosting or hiring forces it, **form the PH entity** (OPC if you own it
   personally; domestic corp if the US LLC owns it).
4. Sign the **3 intercompany contracts**, set arm's-length pricing, and get a **cross-border CPA**
   for Form 5471/FBAR/treaty work.
