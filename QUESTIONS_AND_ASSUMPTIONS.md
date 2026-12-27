# Questions and assumptions
| Question for the council | Why it matters | My assumption |
|---|---|---|
| How was the invoice paid twice? | It decides which duplicate check matters | Same invoice entered twice |
| Can the tool read old payment records? | Old payments can be duplicated | No |
| Are invoice numbers unique per vendor? | Used to block duplicates | Yes |
| Which currencies and tax types? | Total check | One currency, subtotal + tax - discount |
| What rounding difference is allowed? | False warnings | 0.02 |
| Are there credit notes or part payments? | Negative or repeated values | Not handled |
| Who can approve? Is a second person needed? | Fraud risk | One clerk |
| Can invoices be sent to an outside AI? Where must data stay? | Privacy | Test data only until agreed |
| How long must records be kept? | Storage and audit | Not decided; nothing is deleted |
| Which payment system is used? | Export later | No connection; nothing is paid |
