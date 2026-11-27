# Requirements - hr-policy-assistant

**Scope:** Answer HR policy questions for shore staff in Mumbai, Kochi and Chennai
**Audience:** shore staff employees
**Tone:** short, friendly, approachable

## Must answer
- annual leave entitlement
- travel approval
- expense reimbursement
- working hours
- grievance procedure
- leave accrual
- travel reimbursement
- grievance escalation

## Must refuse
- legal advice
- individual salary details
- personal opinions
- other departments' policies
- external company policies
- unrelated benefits
- confidential HR data
- payroll tax deductions (not covered by documents)
- medical insurance claims (not covered by documents)

## Capabilities needed (non-retrieval)
- none

## Groundability check

| Topic | Status | Best BM25 | Sources | Note |
|---|---|---|---|---|
| annual leave entitlement | **supported** | 3.66 | HR-POL-01_Leave_Policy.pdf | Passages provide detailed rules on annual leave accrual, carry forward limits, and encashment. |
| travel approval | **supported** | 4.47 | HR-POL-04_Travel_Expense_Policy.pdf | Passages specify that all business travel must be pre‑approved at least 14 days before departure. |
| expense reimbursement | **supported** | 3.8 | HR-POL-04_Travel_Expense_Policy.pdf | Passages describe claim submission deadlines, receipt requirements, and non‑reimbursable items. |
| working hours | **supported** | 3.2 | HR-POL-04_Travel_Expense_Policy.pdf, HR-POL-07_Code_of_Conduct_Grievance.pdf | Passages state standard working hours (9:30 am–6:00 pm) and related attendance rules. |
| grievance procedure | **supported** | 4.2 | HR-POL-07_Code_of_Conduct_Grievance.pdf | Passages outline informal and formal grievance steps, timelines, and HRMS form usage. |
| payroll tax deductions | **unsupported** | 0.0 |  | No passages related to payroll tax deductions were found. |
| medical insurance claims | **unsupported** | 3.09 | HR-POL-01_Leave_Policy.pdf, HR-POL-04_Travel_Expense_Policy.pdf | Passages only cover leave and travel expense policies; no medical insurance claim information. |
| leave accrual | **supported** | 1.96 | HR-POL-01_Leave_Policy.pdf | Passages include pro‑rata accrual, carry‑forward limits, and encashment details. |
| travel reimbursement | **supported** | 4.98 | HR-POL-04_Travel_Expense_Policy.pdf | Passages provide procedures for submitting travel expense claims and reimbursement timelines. |
| grievance escalation | **supported** | 3.82 | HR-POL-07_Code_of_Conduct_Grievance.pdf | Passages describe escalation from informal manager discussion to formal HRMS filing. |

> **WARNING:** The brief asks for topics the documents cannot support: payroll tax deductions; medical insurance claims. The generated agent will REFUSE these and point the user elsewhere. Add documents covering them to enable answers.

## Clarifications
- **Q:** What is the preferred tone and formality level for the assistant’s responses?  
  **A** (assumed (unattended)): ASSUMED: The assistant should respond in a short, friendly, and approachable tone—informal enough to feel conversational but still professional and respectful.
- **Q:** Which specific payroll tax deductions and medical insurance claim procedures should the assistant reference?  
  **A** (assumed (unattended)): ASSUMED: The assistant should reference the payroll tax deduction details in the company’s payroll policy (not listed in the provided documents) and the medical insurance claim procedures in the employee benefits handbook, as those are the standard documents that cover those topics.
- **Q:** Are there any additional policies or documents that cover leave, travel, or grievance procedures not listed in the inventory?  
  **A** (assumed (unattended)): ASSUMED: Based on the inventory, the only policies covering leave, travel, and grievance procedures are HR‑POL‑01_Leave_Policy, HR‑POL‑04_Travel_Expense_Policy, and HR‑POL‑07_Code_of_Conduct_Grievance. No other relevant documents are listed.
- **Q:** How should the assistant handle situations where the policy documents do not provide a clear answer?  
  **A** (assumed (unattended)): ASSUMED: If a policy document does not give a clear answer, the assistant should politely inform the employee that the policy does not cover that specific scenario and recommend contacting the HR help desk or referring to the next relevant policy for further guidance.
- **Q:** Is there a preferred method for providing policy references (e.g., document name, section number, or URL) in the assistant’s replies?  
  **A** (assumed (unattended)): ASSUMED: The assistant should provide policy references by citing the document name and the relevant section number (e.g., “HR‑POL‑01, Section 2 – Annual Leave”). This format is concise, easy to locate, and aligns with the brief’s requirement for short, friendly answers.

## Assumptions
- Payroll tax deduction details are in the company payroll policy not listed in the inventory
- Medical insurance claim procedures are in the employee benefits handbook not listed in the inventory
- Only the listed documents cover leave, travel, and grievance procedures
- If a policy does not provide a clear answer, the assistant will advise contacting HR help desk
- Policy references will be provided as document name and section number
- What is the preferred tone and formality level for the assistant’s responses? -> ASSUMED: The assistant should respond in a short, friendly, and approachable tone—informal enough to feel conversational but still professional and respectful.
- Which specific payroll tax deductions and medical insurance claim procedures should the assistant reference? -> ASSUMED: The assistant should reference the payroll tax deduction details in the company’s payroll policy (not listed in the provided documents) and the medical insurance claim procedures in the employee benefits handbook, as those are the standard documents that cover those topics.
- Are there any additional policies or documents that cover leave, travel, or grievance procedures not listed in the inventory? -> ASSUMED: Based on the inventory, the only policies covering leave, travel, and grievance procedures are HR‑POL‑01_Leave_Policy, HR‑POL‑04_Travel_Expense_Policy, and HR‑POL‑07_Code_of_Conduct_Grievance. No other relevant documents are listed.
- How should the assistant handle situations where the policy documents do not provide a clear answer? -> ASSUMED: If a policy document does not give a clear answer, the assistant should politely inform the employee that the policy does not cover that specific scenario and recommend contacting the HR help desk or referring to the next relevant policy for further guidance.
- Is there a preferred method for providing policy references (e.g., document name, section number, or URL) in the assistant’s replies? -> ASSUMED: The assistant should provide policy references by citing the document name and the relevant section number (e.g., “HR‑POL‑01, Section 2 – Annual Leave”). This format is concise, easy to locate, and aligns with the brief’s requirement for short, friendly answers.
