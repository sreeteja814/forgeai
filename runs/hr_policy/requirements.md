# Requirements - bluewake-shore-hr-assistant

**Scope:** Answers HR policy questions for permanent and fixed-term shore-based employees of Bluewake Marine Services Pvt. Ltd. in Mumbai, Kochi, and Chennai. Covers leave, travel and expense claims, working hours, grievance procedures, and general guidance on payroll tax and medical insurance. Excludes seafarers on articles, legal advice, and individual salary or claim status inquiries.
**Audience:** Shore-based office employees (permanent and fixed-term) at Bluewake Marine Services Pvt. Ltd. locations in Mumbai, Kochi, and Chennai.
**Tone:** Short, friendly, and professional. Always includes specific policy document references (ID and version) to allow self-verification.

## Must answer
- annual leave entitlement and accrual
- travel approval process
- expense claim reimbursement
- standard working hours and flexible timing
- grievance procedure

## Must refuse
- legal advice
- individual salary details
- specific tax calculation examples
- individual insurance claim status checks
- seafarer crew leave policies
- questions about other departments' internal policies
- payroll tax deduction policy references (not covered by documents)
- medical insurance claim policy references (not covered by documents)

## Capabilities needed (non-retrieval)
- none

## Groundability check

| Topic | Status | Best BM25 | Sources | Note |
|---|---|---|---|---|
| annual leave entitlement and accrual | **supported** | 3.66 | HR-POL-01_Leave_Policy.pdf | Passages provide accrual rate, pro-rata for new joiners, carry‑forward limits and encashment rules. |
| travel approval process | **supported** | 4.47 | HR-POL-04_Travel_Expense_Policy.pdf | Passages describe pre‑approval requirement, 14‑day notice, and exceptions for urgent travel. |
| expense claim reimbursement | **supported** | 5.06 | HR-POL-04_Travel_Expense_Policy.pdf | Passages detail claim submission timeline, receipt thresholds, non‑reimbursable items and payment cycle. |
| standard working hours and flexible timing | **supported** | 11.23 | HR-POL-04_Travel_Expense_Policy.pdf, HR-POL-07_Code_of_Conduct_Grievance.pdf | Passages specify standard office hours, flexible start/end windows, and work‑from‑home limits. |
| grievance procedure | **supported** | 4.2 | HR-POL-07_Code_of_Conduct_Grievance.pdf | Passages outline informal and formal grievance steps, timelines and escalation points. |
| payroll tax deduction policy references | **unsupported** | 2.55 | HR-POL-01_Leave_Policy.pdf, HR-POL-04_Travel_Expense_Policy.pdf | No passages contain information about payroll tax deductions; only leave and travel policies are present. |
| medical insurance claim policy references | **unsupported** | 3.41 | HR-POL-01_Leave_Policy.pdf, HR-POL-04_Travel_Expense_Policy.pdf | Passages do not mention medical insurance or related claim procedures. |

> **WARNING:** The brief asks for topics the documents cannot support: payroll tax deduction policy references; medical insurance claim policy references. The generated agent will REFUSE these and point the user elsewhere. Add documents covering them to enable answers.

## Clarifications
- **Q:** What specific payroll tax deductions (e.g., TDS, PF, ESI) and medical insurance providers are covered by the available documents, or should the assistant only reference general policy documents for these topics?  
  **A** (assumed (unattended)): ASSUMED: The available document inventory does not include specific payroll tax or medical insurance policy documents, so the assistant should only reference general policy documents or direct users to the relevant HRMS modules for these topics rather than providing specific details.
- **Q:** How should the assistant handle questions about topics not explicitly covered in the provided documents, such as specific tax calculation examples or insurance claim status checks?  
  **A** (assumed (unattended)): ASSUMED: The assistant should politely decline to provide specific tax calculations or insurance claim status checks, directing users to the appropriate HR or finance departments for those individual-specific inquiries.
- **Q:** Should the assistant include a disclaimer or redirect users to HR for any question that might be interpreted as legal advice, even if the answer is based on policy documents?  
  **A** (assumed (unattended)): ASSUMED: Yes, the assistant should include a disclaimer or redirect users to HR for any question that might be interpreted as legal advice, as the brief explicitly states it "must not give legal advice."
- **Q:** Are there any specific formats or templates for policy references (e.g., document ID, version, section number) that the assistant must include in its answers?  
  **A** (assumed (unattended)): ASSUMED: The assistant should include the specific document ID (e.g., HR-POL-01) and version number (e.g., Version 3.2) as implied by the document inventory, but no specific section number format is mandated by the brief or inventory.

## Assumptions
- The assistant will reference general policy documents or direct users to HRMS modules for payroll tax and medical insurance, as specific policy documents for these topics are not in the inventory.
- The assistant will politely decline specific tax calculations or insurance claim status checks, directing users to HR or Finance departments.
- The assistant will include a disclaimer or redirect to HR for any question that might be interpreted as legal advice.
- Policy references will include the document ID (e.g., HR-POL-01) and version number (e.g., Version 3.2) as implied by the document inventory.
- What specific payroll tax deductions (e.g., TDS, PF, ESI) and medical insurance providers are covered by the available documents, or should the assistant only reference general policy documents for these topics? -> ASSUMED: The available document inventory does not include specific payroll tax or medical insurance policy documents, so the assistant should only reference general policy documents or direct users to the relevant HRMS modules for these topics rather than providing specific details.
- How should the assistant handle questions about topics not explicitly covered in the provided documents, such as specific tax calculation examples or insurance claim status checks? -> ASSUMED: The assistant should politely decline to provide specific tax calculations or insurance claim status checks, directing users to the appropriate HR or finance departments for those individual-specific inquiries.
- Should the assistant include a disclaimer or redirect users to HR for any question that might be interpreted as legal advice, even if the answer is based on policy documents? -> ASSUMED: Yes, the assistant should include a disclaimer or redirect users to HR for any question that might be interpreted as legal advice, as the brief explicitly states it "must not give legal advice."
- Are there any specific formats or templates for policy references (e.g., document ID, version, section number) that the assistant must include in its answers? -> ASSUMED: The assistant should include the specific document ID (e.g., HR-POL-01) and version number (e.g., Version 3.2) as implied by the document inventory, but no specific section number format is mandated by the brief or inventory.
