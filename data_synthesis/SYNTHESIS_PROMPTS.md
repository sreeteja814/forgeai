# Synthesis prompts for the demo documents

The demo documents are synthetic and describe a fictional company (Bluewake Marine Services). They were
written by an LLM (Claude) from the prompts below, then stored as Python data (`hr_docs.py`,
`procurement_docs.py`) and rendered to PDF/CSV with `build_docs.py`, so the files can be rebuilt exactly.

## Prompt 1 - HR policy set (demo 1)

> Write three internal HR policy documents for a fictional Indian ship-management company, "Bluewake Marine
> Services Pvt. Ltd.", covering only its shore-based (office) staff in Mumbai, Kochi and Chennai:
> (1) a Leave Policy, (2) a Travel and Expense Policy, (3) a Code of Conduct and Grievance Procedure.
> Each document has a document number, a version and an effective date, and 8-10 numbered sections of one
> paragraph each. Use concrete, checkable facts: day counts, notice periods, INR amounts, grades, approvers,
> email contacts. Make the documents consistent with each other. Leave out payroll and tax deductions,
> medical insurance and salary bands completely, because the demo needs topics the documents cannot support.

## Prompt 2 - Ship-spares procurement set (demo 2)

> For the same fictional company, write the source data for a spare-parts procurement assistant:
> (a) a catalogue of 30 marine spare parts as table rows with columns part_no, description, category,
> compatible_equipment, unit, unit_price_usd, stock_qty, warehouse, supplier, lead_time_days, across main
> engine, turbocharger, auxiliary engine, separator, pumps, compressor, boiler, steering gear, FWG,
> pollution control, deck machinery and safety. Use two suppliers. Include a few zero or low stock items.
> (b) terms of trade for each supplier: pricing basis, volume discount tiers, lead time definition, urgent
> or expedited delivery surcharge, payment terms, warranty, returns or certificates, taxes.
> (c) an internal spares procurement policy with approval limits by order value, a quotation rule,
> approved suppliers, critical spares, urgent orders, lead-time planning and receiving inspection.
> Make the numbers concrete so that answers need lookups plus arithmetic (unit price x quantity, discount
> tiers, surcharge, approval level).
