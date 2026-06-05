# 03 — Philippine Entity Registration

The Philippines has **no "LLC."** The closest single-owner equivalent introduced by the **Revised
Corporation Code (RA 11232)** is the **One Person Corporation (OPC)** — a corporation with a single
stockholder that still gives you limited liability.

> **Do you even need a PH entity yet?** Probably not on day one. You can build and sell software from
> the US LLC. Form the PH entity when you actually: (a) hire Philippine employees, (b) host/serve
> EMR data inside the Philippines, or (c) sell/contract into the PH domestic market. Forming too
> early just adds annual compliance cost. See Doc 04 for timing.

---

## Entity options in the Philippines

| Vehicle | Owners | Best for |
|---------|--------|----------|
| **One Person Corporation (OPC)** | 1 (a natural person, trust, or estate) | Solo founder wanting limited liability — **your default** |
| **Domestic Corporation** | 2–15 incorporators | If you take on PH co-owners/investors |
| **Sole Proprietorship (DTI)** | 1 | Cheapest/simplest but **no liability protection** — avoid for health data |
| **Branch / Rep Office** | foreign parent | If you keep everything under the US LLC and just extend it to PH |

---

## ⚠️ Foreign-ownership rules (read this first if you, a US entity, will own it)

If the owner is a **foreigner or a foreign company (your US LLC)**, the Philippines' **Foreign
Investments Act** and the **Foreign Investment Negative List (FINL)** apply:

- **Software development / IT-BPO that is export-oriented** (you sell mostly to the US/abroad):
  generally allowed up to **100% foreign ownership** with **low minimum capital**.
- **Selling to the Philippine domestic market** as a foreign-owned company: you're a "domestic market
  enterprise" and must put in a **minimum paid-up capital of US\$200,000**. This drops to
  **US\$100,000** if you either (a) use advanced technology, or (b) employ at least **15 direct
  Filipino employees** (the employee threshold was reduced under recent amendments — **verify the
  current number with the BOI/SEC**).
- **Healthcare delivery / practice of a profession (nursing, medicine):** these are **restricted or
  reserved for Filipinos** under the FINL and professional-regulation laws. **Selling EMR/automation
  *software* is fine; *practicing* nursing/medicine or running certain health facilities is not.**
  Keep your PH entity scoped as a **technology/software company**, not a healthcare provider.

> **Practical takeaway:** Structure the PH entity as an **export-oriented software/IT company** to
> stay at low capital and 100% foreign ownership. If you later sell EMR *into* PH hospitals as a
> domestic-market product, budget for the US\$100k–\$200k capital rule or partner with a
> majority-Filipino-owned company.

---

## OPC registration steps (with the SEC)

1. **Reserve the company name** — via the SEC's **eSPARC / CRS** online portal (name verification +
   reservation). The name ends in **"OPC"** (e.g., *Blessed Hand Health OPC*).
2. **Prepare the Articles of Incorporation for an OPC** — SEC has a specific OPC template. Includes:
   - Single stockholder's details and capital.
   - **Nominee and Alternate Nominee** — *required for an OPC.* These are people who take over
     managing the company if you die or become incapacitated. You file their **written consent.**
3. **Appoint officers within 15 days of incorporation, and notify SEC within 5 days of appointment:**
   - The single stockholder is automatically the **President** (and can be self-appointed **Treasurer**).
   - You **must** appoint a **Corporate Secretary** — and the secretary **cannot be the single
     stockholder.** Must be a Philippine resident citizen.
   - If you make yourself Treasurer, you typically post a **surety bond** (amount scales with capital;
     renewed every 2 years).
4. **Capital** — OPCs generally have **no minimum authorized capital stock** *unless* a specific law
   (or the foreign-ownership rule above) requires it.
5. **Pay SEC filing/registration fees** and receive the **Certificate of Incorporation.**
6. **Get a Tax Identification Number + register with the BIR** (Bureau of Internal Revenue):
   - Register the company, books of accounts, and official receipts/invoices.
   - Pay the documentary stamp tax and annual registration fee.
7. **Local government permits:**
   - **Barangay clearance** (local district).
   - **Mayor's / Business Permit** from the city/municipality.
8. **Register with the mandatory employer agencies** (once you hire): **SSS** (social security),
   **PhilHealth**, and **Pag-IBIG** (housing fund).
9. **Open a corporate bank account** with the SEC certificate, BIR registration, and IDs.

> **OPC bonus:** Unlike ordinary corporations, an **OPC is NOT required to file corporate Bylaws**
> with the SEC. Its governance lives in the Articles + the officer appointments. (Ordinary domestic
> corporations *do* file Bylaws — see Doc 07.)

---

## Data privacy / health compliance in the Philippines (mandatory for EMR)

- **Data Privacy Act of 2012 (RA 10173)** governs all personal + sensitive personal information.
  **Health data is "sensitive personal information"** with stricter rules.
- **Register with the National Privacy Commission (NPC)** and **appoint a Data Protection Officer
  (DPO).** NPC registration is required once you process sensitive data at scale.
- Implement the NPC's required **organizational, physical, and technical security measures**;
  maintain a breach-notification process.
- **Cross-border transfer** (PH patient data → US cloud) requires lawful basis + contractual
  safeguards. Plan your hosting architecture around this from the start (e.g., PH data stays in a
  PH/regional region for the "local" EMR tier; only the higher cloud tier syncs abroad with consent).
- **DOH / facility rules:** EMR *software* itself isn't licensed, but hospitals you sell to must meet
  DOH electronic-records standards — align your product so it helps them comply.

---

## Rough PH OPC cost snapshot (software entity)
| Item | Typical cost |
|------|--------------|
| SEC name reservation + registration | a few thousand PHP (scales with capital) |
| BIR registration + documentary stamp + books | a few thousand PHP |
| Barangay + Mayor's permit | varies by city |
| Treasurer's surety bond (if self-treasurer) | scales with capital |
| Corporate Secretary (if outsourced) | retainer |
| **Foreign-owned domestic-market capital** | **US\$100k–\$200k if applicable** (often N/A for export-oriented) |

> Figures move yearly — confirm on **sec.gov.ph**, **bir.gov.ph**, and **boi.gov.ph**, and use a
> local corporate lawyer/accountant for the OPC filing; it's inexpensive there and avoids rejections.
