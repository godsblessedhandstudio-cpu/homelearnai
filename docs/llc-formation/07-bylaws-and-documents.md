# 07 — Bylaws & Document Checklist

Quick clarification on terminology, because it trips people up:

- **U.S. LLCs do NOT have "bylaws."** Bylaws are a *corporation* concept. The LLC equivalent is the
  **Operating Agreement.** (If you ever convert to or form a *corporation*, then you'd write Bylaws.)
- **Philippine entities:** an ordinary **corporation files Bylaws** with the SEC, but a **One Person
  Corporation (OPC) is exempt from filing Bylaws** — its governance lives in the Articles +
  officer appointments.

So your real document set is below.

---

## A. U.S. LLC — required & recommended documents

### Must-have
1. **Articles of Organization** — filed with the Secretary of State; creates the LLC. *(Doc 02, Step 3)*
2. **Operating Agreement (single-member)** — your internal governance "constitution." Proves the LLC
   is separate from you (protects the liability shield). **Template provided** →
   [`templates/operating-agreement-single-member.md`](templates/operating-agreement-single-member.md).
3. **EIN confirmation letter (IRS CP-575)** — your federal tax ID. *(Doc 02, Step 5)*
4. **Initial Organizational Resolutions / Statement of Organizer** — documents your initial decisions
   (adopting the Operating Agreement, appointing yourself manager, authorizing the bank account).
   **Template provided** → [`templates/organizational-resolutions.md`](templates/organizational-resolutions.md).
5. **Banking Resolution** — authorizes you to open/operate the business bank account. (Included in the
   resolutions template.)
6. **BOI / FinCEN report** — *if currently required* (status in flux, see Doc 02, Step 7).

### Brand / IP
7. **DBA ("Doing Business As") registrations** — one per brand (books imprint, health brand).
8. **IP Assignment Agreement** — assigns any IP you (or contractors) create to the LLC. Critical so
   the *company* owns the code/illustrations/trademarks, not you personally or a contractor.
9. **Trademark applications** (USPTO) — for the brand name(s) and logo, when you have revenue.

### Operating documents you'll need as you grow
10. **Independent Contractor Agreements** (with work-for-hire + IP assignment) — for any developer,
    illustrator, or VA. Essential for the PH developers.
11. **Client/Customer Services Agreement + SaaS Terms of Service + Privacy Policy** — for the software.
12. **Business Associate Agreement (BAA)** template — signed with each healthcare customer (HIPAA).
13. **Data Processing Agreement (DPA)** — for handling customer/patient data.
14. **NDA / Mutual NDA** — for partner/investor conversations.
15. **Insurance policies** — general liability, professional liability (E&O), and **cyber liability**
    (the health products make this important).

### For the books business specifically
16. **Illustration/author work-for-hire or licensing agreements** (if you hire illustrators/writers).
17. **Copyright registrations** for each book (separate from trademark — protects the actual work).
18. **Publishing/distribution agreements** (KDP, IngramSpark, etc. terms).

### Financial / tax records (keep these clean — they preserve your liability shield)
19. Separate business bank + card statements; bookkeeping ledger.
20. Annual report filings + franchise-tax records.
21. Tax returns (Schedule C or the entity return your CPA recommends).

---

## B. Philippine entity — required documents

### If you form a **One Person Corporation (OPC)** *(no bylaws required)*
1. **Articles of Incorporation (OPC form)** — filed with the SEC. *(Doc 03)*
2. **Written Consent of the Nominee and Alternate Nominee** — mandatory for an OPC (they take over if
   you're incapacitated/deceased).
3. **Appointment + acceptance of officers** — Corporate Secretary (cannot be you), Treasurer (can be
   you, usually with a **surety bond**), and notice to SEC.
4. **Treasurer's surety bond** — if you act as your own Treasurer.
5. **BIR registration** — Certificate of Registration, registered **books of accounts**, authority to
   print/issue **official receipts/invoices**.
6. **Barangay Clearance + Mayor's/Business Permit.**
7. **SSS / PhilHealth / Pag-IBIG** employer registration (once you hire).

### If you form an ordinary **Domestic Corporation** (e.g., US LLC owns it) *(bylaws ARE required)*
8. **Articles of Incorporation** *and* **Corporate Bylaws** — both filed with the SEC. Bylaws cover:
   board structure, officers, meetings, quorum, fiscal year, share transfers, etc.
9. **Treasurer's Affidavit** + bank certificate of paid-up capital.
10. Same BIR / local-permit / SSS-PhilHealth-PagIBIG set as above.

### Data-privacy documents (because of EMR/health data) — *both entity types*
11. **NPC registration** (National Privacy Commission) for sensitive personal information processing.
12. **Appointment of a Data Protection Officer (DPO).**
13. **Privacy Manual / Privacy Impact Assessment** and breach-response procedures (NPC requires these).

---

## C. Cross-border / intercompany documents (US ↔ PH)
1. **Intercompany Services Agreement** — PH entity bills the US parent for dev/hosting/support.
2. **IP Assignment / IP License** — keeps core IP in the US parent.
3. **Data Processing Agreement** between the entities (HIPAA + Data Privacy Act bridge).
4. **Transfer-pricing memo** — justifies the intercompany rate as arm's-length.
5. US tax forms via your CPA: **Form 5471** (US owner of foreign corp), **FBAR/FinCEN 114** (foreign
   bank accounts >\$10k), treaty-relief forms.

---

## D. Master "open in this order" checklist

```
US SIDE
[ ] 1. Name cleared (state search + USPTO + domain)        → Doc 01
[ ] 2. Articles of Organization filed                       → Doc 02
[ ] 3. Operating Agreement signed                           → template
[ ] 4. EIN obtained                                         → Doc 02
[ ] 5. Organizational + banking resolutions signed          → template
[ ] 6. Business bank account opened                         → Doc 02
[ ] 7. DBAs registered (books brand, health brand)          → Doc 01
[ ] 8. BOI report (if required)                             → Doc 02
[ ] 9. Contractor + IP-assignment agreements in place       → this doc
[ ] 10. SaaS ToS, Privacy Policy, BAA, DPA drafted          → this doc
[ ] 11. Insurance (GL, E&O, cyber) bound                    → this doc

PH SIDE (when triggered — see Doc 04)
[ ] 12. SEC name reserved                                   → Doc 03
[ ] 13. Articles (+ Bylaws if corp) filed; nominees consent → Doc 03
[ ] 14. Officers appointed; surety bond                     → Doc 03
[ ] 15. BIR registration + books + receipts                 → Doc 03
[ ] 16. Barangay + Mayor's permits                          → Doc 03
[ ] 17. NPC registration + DPO appointed                    → Doc 03
[ ] 18. SSS/PhilHealth/Pag-IBIG (on hiring)                 → Doc 03

CROSS-BORDER
[ ] 19. Intercompany Services Agreement                     → Doc 04
[ ] 20. IP Assignment to US parent                          → Doc 04
[ ] 21. Transfer-pricing memo                               → Doc 04
[ ] 22. CPA engaged for Form 5471 / FBAR / treaty           → Doc 04
```
