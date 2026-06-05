# 02 — U.S. LLC Registration (Single-Member)

A single-member LLC (SMLLC) is the right starting structure: liability protection + simple
"pass-through" taxes (by default the IRS treats it as a "disregarded entity," so profit/loss flows
onto your personal return — no separate corporate tax).

---

## Step 0 — Choose your formation state

For a solo founder, **form in the state where you actually live and work.** The "form in
Wyoming/Delaware to save money" advice mostly applies to companies raising VC or with no physical
home base. If you form out-of-state but operate from your home state, you'll have to **register as a
"foreign LLC"** in your home state anyway — paying *both* states' fees.

| State | When it makes sense | Notes |
|-------|--------------------|-------|
| **Your home state** | Default for almost everyone | One set of fees; simplest taxes |
| **Wyoming** | You want low cost + privacy, no physical office tying you down | No state income tax, ~\$100 filing, strong privacy, ~\$60 annual report |
| **Delaware** | You plan to raise venture capital later | Investor-familiar law; franchise tax + registered-agent cost |
| **New Mexico** | Maximum privacy, lowest ongoing cost | No annual report |

> **Recommendation:** Home state unless you have a specific reason. If you're location-independent
> and privacy matters, **Wyoming** is the popular solo-founder pick.

---

## Step 1 — Pick the legal name + check availability
- Run the Secretary of State entity search for your state.
- Name must include an identifier: **"LLC"** or **"L.L.C."**
- See Doc 01 for the holding-company + DBA structure. The **legal** name can be plain
  (e.g., *God's Blessed Hand Holdings LLC*); brands ride on top as DBAs.

## Step 2 — Appoint a Registered Agent
- Required in every state: a person/company with a physical in-state address to receive legal mail.
- You can be your own agent (your address becomes public) or pay a service (~\$50–\$150/yr) to keep
  your home address private and never miss a legal notice. **Use a service** if you work from home.

## Step 3 — File the Articles of Organization
- The core formation document, filed with the Secretary of State.
- Typical fields: LLC name, registered agent, principal address, management structure
  (**member-managed** for a solo owner), organizer name.
- **Filing fee:** ~\$50–\$500 depending on state (e.g., NM ~\$50, WY ~\$100, CA \$70 + \$800/yr
  franchise tax — California is expensive).
- Approval: instant to ~2 weeks depending on state.

## Step 4 — Create an Operating Agreement
- Even as a single member, **write one.** It's what proves the LLC is a real, separate entity
  (reinforcing your liability shield) and many banks ask for it.
- Use [`templates/operating-agreement-single-member.md`](templates/operating-agreement-single-member.md).
- Not filed with the state — kept in your records.

## Step 5 — Get an EIN (Employer Identification Number)
- Free from the IRS (irs.gov, online, issued instantly). It's your business's tax ID.
- Needed to open a bank account, hire, and file taxes. Don't use your SSN for business.

## Step 6 — Open a business bank account
- Bring: Articles of Organization, EIN letter, Operating Agreement, ID.
- **Never commingle** personal and business money — commingling is the #1 way solo owners
  accidentally "pierce the veil" and lose liability protection.
- Get a business debit/credit card and accounting software (Wave is free; QuickBooks/Xero paid).

## Step 7 — File the Beneficial Ownership Information (BOI) report — *verify current status*
- Under the **Corporate Transparency Act**, LLCs historically had to report their beneficial owners
  to **FinCEN**.
- ⚠️ **This rule is in flux.** In **March 2025**, FinCEN issued an interim rule that **exempted U.S.
  domestic companies** from BOI reporting (limiting it to certain foreign companies). **Confirm the
  current requirement on fincen.gov/boi before relying on this** — it has been litigated and changed
  multiple times. If required, filing is free and done online.

## Step 8 — State/local licenses, permits & taxes
- **General business license** (city/county) — many localities require one.
- **Sales tax permit** — if you sell physical books direct-to-consumer, you may need to collect
  sales tax.
- **Home-occupation permit** — if running from home.
- **Healthcare-specific:** selling software (SaaS) generally doesn't require a medical license, but
  if you ever provide clinical services you'd need licensure. Selling an EMR to providers is a
  product sale, not practicing medicine.

## Step 9 — Set up the compliance/PHI layer (because of the health products)
- **HIPAA:** as a vendor handling PHI on behalf of providers, you're a **Business Associate.** You'll
  sign **Business Associate Agreements (BAAs)** with each provider customer, and need a BAA with your
  cloud host (AWS/GCP/Azure all offer HIPAA-eligible services + BAAs).
- Implement HIPAA Security Rule safeguards (encryption, access controls, audit logs, breach plan).
- Consider **cyber-liability + professional-liability (E&O) insurance** before your first health
  customer.

## Step 10 — Ongoing compliance
- **Annual/biennial report** to the state (small fee).
- **Franchise tax** in some states (CA \$800/yr; TX margin tax above a revenue threshold).
- **Estimated quarterly federal taxes** (self-employment tax applies to SMLLC profit).
- **Renew DBAs / business license** as required.
- Once profit is consistent (~\$40k+/yr net), ask your CPA about an **S-corp tax election** to reduce
  self-employment tax.

---

## Quick cost snapshot (home state, solo, year 1)
| Item | Typical cost |
|------|--------------|
| Articles of Organization filing | \$50–\$200 (CA \$70 + \$800 franchise) |
| Registered agent (optional) | \$0–\$150 |
| EIN | Free |
| Operating Agreement (DIY w/ template) | \$0 |
| DBA registration (per brand) | \$10–\$100 each |
| Business license | \$0–\$100 |
| Accounting software | \$0–\$30/mo |
| **Rough total** | **~\$150–\$600** (ex-CA) |
