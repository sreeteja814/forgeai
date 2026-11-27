"""Synthetic ship-spares procurement data for demo 2 (LLM-generated from SYNTHESIS_PROMPTS.md, prompt 2).
Catalogue rows are listed explicitly so the CSV is reproducible. Companies are fictional."""

CATALOGUE_COLUMNS = ["part_no", "description", "category", "compatible_equipment", "unit", "unit_price_usd",
                     "stock_qty", "warehouse", "supplier", "lead_time_days"]

CATALOGUE = [
    ["PMS-1001", "Fuel injector nozzle", "Main engine", "MAN B&W 6S50MC-C", "piece", "412.00", "18", "Singapore", "Poseidon Marine Supplies", "10"],
    ["PMS-1002", "Exhaust valve spindle", "Main engine", "MAN B&W 6S50MC-C", "piece", "2850.00", "3", "Singapore", "Poseidon Marine Supplies", "28"],
    ["PMS-1003", "Piston ring set (1 cylinder)", "Main engine", "MAN B&W 6S50MC-C", "set", "1340.00", "6", "Singapore", "Poseidon Marine Supplies", "21"],
    ["PMS-1004", "Cylinder liner O-ring kit", "Main engine", "MAN B&W 6S50MC-C", "kit", "96.50", "40", "Rotterdam", "Poseidon Marine Supplies", "7"],
    ["PMS-1005", "Starting air valve overhaul kit", "Main engine", "MAN B&W 6S50MC-C", "kit", "268.00", "9", "Rotterdam", "Poseidon Marine Supplies", "14"],
    ["HLE-2001", "Turbocharger bearing set", "Turbocharger", "ABB TPL65", "set", "3120.00", "2", "Mumbai", "Harbourline Engineering", "35"],
    ["HLE-2002", "Turbocharger nozzle ring", "Turbocharger", "ABB TPL65", "piece", "5480.00", "0", "Mumbai", "Harbourline Engineering", "45"],
    ["HLE-2003", "Air filter silencer element", "Turbocharger", "ABB TPL65", "piece", "188.00", "14", "Mumbai", "Harbourline Engineering", "10"],
    ["PMS-1101", "Generator fuel pump plunger", "Auxiliary engine", "Yanmar 6EY18ALW", "piece", "534.00", "7", "Singapore", "Poseidon Marine Supplies", "12"],
    ["PMS-1102", "Aux engine cylinder head gasket", "Auxiliary engine", "Yanmar 6EY18ALW", "piece", "74.00", "30", "Singapore", "Poseidon Marine Supplies", "7"],
    ["PMS-1103", "Aux engine lube oil filter cartridge", "Auxiliary engine", "Yanmar 6EY18ALW", "piece", "38.50", "120", "Rotterdam", "Poseidon Marine Supplies", "5"],
    ["HLE-2101", "Purifier bowl O-ring kit", "Separator", "Alfa Laval MOPX 207", "kit", "142.00", "22", "Mumbai", "Harbourline Engineering", "8"],
    ["HLE-2102", "Purifier gravity disc set", "Separator", "Alfa Laval MOPX 207", "set", "610.00", "4", "Mumbai", "Harbourline Engineering", "20"],
    ["HLE-2103", "Purifier vertical shaft bearing", "Separator", "Alfa Laval MOPX 207", "piece", "455.00", "5", "Mumbai", "Harbourline Engineering", "18"],
    ["HLE-2201", "Centrifugal pump mechanical seal 45mm", "Pumps", "Naniwa FCV-125", "piece", "295.00", "11", "Mumbai", "Harbourline Engineering", "12"],
    ["HLE-2202", "Pump impeller bronze 125mm", "Pumps", "Naniwa FCV-125", "piece", "720.00", "2", "Mumbai", "Harbourline Engineering", "30"],
    ["HLE-2203", "Pump shaft sleeve", "Pumps", "Naniwa FCV-125", "piece", "160.00", "8", "Mumbai", "Harbourline Engineering", "14"],
    ["PMS-1201", "Air compressor valve plate kit", "Compressor", "Sperre HV2/200", "kit", "385.00", "6", "Rotterdam", "Poseidon Marine Supplies", "15"],
    ["PMS-1202", "Compressor piston ring set", "Compressor", "Sperre HV2/200", "set", "212.00", "10", "Rotterdam", "Poseidon Marine Supplies", "15"],
    ["PMS-1301", "Boiler burner nozzle", "Boiler", "Aalborg OL", "piece", "248.00", "12", "Singapore", "Poseidon Marine Supplies", "10"],
    ["PMS-1302", "Boiler gauge glass kit", "Boiler", "Aalborg OL", "kit", "131.00", "16", "Singapore", "Poseidon Marine Supplies", "7"],
    ["HLE-2301", "Steering gear hydraulic seal kit", "Steering gear", "Rolls-Royce SR642", "kit", "980.00", "3", "Mumbai", "Harbourline Engineering", "25"],
    ["HLE-2302", "Steering gear hydraulic filter", "Steering gear", "Rolls-Royce SR642", "piece", "118.00", "15", "Mumbai", "Harbourline Engineering", "9"],
    ["PMS-1401", "Fresh water generator anode", "Fresh water generator", "Alfa Laval JWP-26", "piece", "64.00", "25", "Singapore", "Poseidon Marine Supplies", "6"],
    ["PMS-1402", "FWG plate heat exchanger gasket", "Fresh water generator", "Alfa Laval JWP-26", "piece", "57.00", "48", "Singapore", "Poseidon Marine Supplies", "6"],
    ["HLE-2401", "Oily water separator coalescer", "Pollution control", "RWO SKIT/S 2.5", "piece", "690.00", "4", "Mumbai", "Harbourline Engineering", "21"],
    ["HLE-2402", "15 ppm bilge alarm sensor cell", "Pollution control", "RWO SKIT/S 2.5", "piece", "1250.00", "1", "Mumbai", "Harbourline Engineering", "40"],
    ["PMS-1501", "Mooring winch brake lining", "Deck machinery", "Kawasaki MW-20", "set", "870.00", "2", "Singapore", "Poseidon Marine Supplies", "30"],
    ["PMS-1502", "Hydraulic hose assembly 1 inch 2m", "Deck machinery", "Kawasaki MW-20", "piece", "92.00", "35", "Rotterdam", "Poseidon Marine Supplies", "5"],
    ["PMS-1601", "Lifeboat release hook service kit", "Safety", "Davit LB-26", "kit", "1540.00", "2", "Rotterdam", "Poseidon Marine Supplies", "28"],
]

POSEIDON = ("Supplier Terms of Trade - Poseidon Marine Supplies Pte. Ltd.", "Agreement ref. BW-SUP-011, valid 1 January 2026 to 31 December 2026", [
("1. Parties and Coverage", "These terms govern purchases of spare parts by Bluewake Marine Services from Poseidon Marine Supplies Pte. Ltd., Singapore, for main engine, auxiliary engine, compressor, boiler, fresh water generator, deck machinery and safety equipment parts listed in the Bluewake spares catalogue."),
("2. Pricing", "Catalogue prices are in US dollars, ex-works from the Singapore or Rotterdam warehouse. Prices are fixed for the agreement period except for items whose raw-material surcharge exceeds 8 percent, which Poseidon may revise with 30 days written notice."),
("3. Volume Discounts", "Poseidon grants a discount on the order value of a single purchase order: 3 percent for orders between USD 5,000 and USD 19,999, 6 percent for orders between USD 20,000 and USD 49,999, and 9 percent for orders of USD 50,000 or more. Discounts do not apply to freight, packing or urgent delivery charges."),
("4. Lead Times", "The lead time stated in the catalogue is counted in calendar days from the date Poseidon confirms the purchase order to the date the goods are ready for dispatch at the warehouse. Order confirmation is issued within 1 working day of receiving a purchase order."),
("5. Urgent Delivery", "For vessels with an operational emergency, Poseidon offers urgent dispatch within 72 hours for in-stock items at a surcharge of 15 percent of the order value, minimum USD 250."),
("6. Delivery to Vessels", "Delivery to a vessel at a port other than Singapore or Rotterdam is arranged through Poseidon's forwarding agent and charged at actual cost plus a 5 percent handling fee."),
("7. Payment Terms", "Payment is due 45 days from the invoice date. A 2 percent early payment discount applies if payment is made within 10 days of the invoice date."),
("8. Warranty", "Parts are warranted against manufacturing defects for 12 months from delivery or 4,000 running hours, whichever comes first. Warranty claims must be submitted with the part serial number and a failure report."),
("9. Returns", "Unused parts in original packaging may be returned within 30 days of delivery subject to a 10 percent restocking fee. Parts ordered specially for Bluewake and not normally stocked cannot be returned."),
])

HARBOURLINE = ("Supplier Terms of Trade - Harbourline Engineering Pvt. Ltd.", "Agreement ref. BW-SUP-014, valid 1 April 2026 to 31 March 2027", [
("1. Coverage", "These terms apply to turbocharger, separator, pump, steering gear and pollution control spare parts supplied by Harbourline Engineering Pvt. Ltd., Mumbai, to Bluewake Marine Services."),
("2. Pricing and Currency", "Prices are quoted in US dollars and invoiced in Indian rupees at the RBI reference rate on the invoice date. Prices include packing and delivery to any vessel or warehouse within Mumbai port limits. Deliveries to other Indian ports are charged at USD 180 per consignment."),
("3. Volume Discounts", "Harbourline offers a flat 5 percent discount on any purchase order with a value of USD 10,000 or more, and 8 percent on purchase orders of USD 40,000 or more. Discounts are calculated on the order value before taxes."),
("4. Lead Times", "Catalogue lead times are in calendar days from the date of the purchase order. Items shown with zero stock are manufactured to order; for these items Harbourline will confirm the delivery date within 3 working days of the purchase order."),
("5. Expedited Orders", "Harbourline can expedite in-stock items for dispatch within 48 hours. Expedited orders carry a surcharge of 10 percent of the order value."),
("6. Taxes", "Goods and Services Tax (GST) at 18 percent is added to all invoices for supplies within India."),
("7. Payment Terms", "Payment is due 30 days from the invoice date. Late payments attract interest at 1.5 percent per month."),
("8. Warranty", "Harbourline warrants parts for 18 months from delivery against defects in material and workmanship. Turbocharger parts are covered only if fitted by an ABB-authorised service engineer."),
("9. Quality Documentation", "Every consignment is supplied with a certificate of conformity. Class certificates (DNV, ABS or IRS) are provided on request at USD 75 per certificate."),
])

POLICY = ("Spares Procurement Policy", "Document PRC-POL-02, Version 4.1, effective 1 February 2026", [
("1. Purpose", "This policy describes how the Technical Purchasing team of Bluewake Marine Services raises, approves and tracks purchase orders for ship spare parts."),
("2. Requisitions", "Spare part requisitions are raised by the vessel's Chief Engineer in the planned maintenance system and reviewed by the fleet superintendent. Purchasing must not place an order without an approved requisition."),
("3. Approval Limits", "Purchase orders up to USD 5,000 may be approved by a Purchasing Officer. Orders above USD 5,000 and up to USD 25,000 require approval by the Purchasing Manager. Orders above USD 25,000 require approval by the Technical Director, and orders above USD 100,000 additionally require approval by the Chief Financial Officer."),
("4. Quotations", "For any order above USD 10,000 Purchasing must obtain at least two competitive quotations unless the part is available only from the original equipment manufacturer or a single approved supplier. The reason for single-source purchase must be recorded in the purchase order."),
("5. Approved Suppliers", "Only suppliers on the Approved Supplier List may be used. Poseidon Marine Supplies and Harbourline Engineering are approved preferred suppliers for 2026. New suppliers must pass the vendor qualification process run by the Quality department."),
("6. Critical Spares", "Critical spares are parts whose failure would stop the main engine, steering gear, power generation or pollution prevention equipment. A minimum of one critical spare must be held on board at all times. When the warehouse stock of a critical spare falls to zero, Purchasing must raise a replenishment order within 2 working days."),
("7. Urgent Orders", "An order is urgent when a vessel cannot sail safely without the part. Urgent orders may be placed with phone approval from the Purchasing Manager, with the written approval completed within 1 working day. Urgent surcharges must be justified in the purchase order."),
("8. Order Lead Time Planning", "Purchasing must place orders so that parts are delivered at least 7 days before the vessel's planned arrival at the delivery port, adding the supplier lead time plus 5 days for shipping to non-warehouse ports."),
("9. Receiving and Inspection", "Received parts must be checked against the purchase order and the certificate of conformity within 3 working days. Damaged or incorrect parts must be reported to the supplier within 7 days of receipt."),
])
