## Summary
A clerk uploads a PDF or photo of an invoice. Gemini reads it, Python rules check the maths and missing values, and the tool flags possible duplicates. The clerk compares with the original, corrects, and approves or rejects. Nothing is paid. Please look at app/rules.py, the backend approval checks, and the verification log. [Add your real result: X of 6 test invoices passed.]
## Assumptions
One clerk, one currency per invoice, invoice numbers unique per vendor, 0.02 rounding, no link to the payment system or old records, only fake data sent to AI.
## How I used AI tools
I gave Claude my requirements. It wrote the code, tests and draft documents. I [say what you ran, checked and changed]. Chat link: [add].
