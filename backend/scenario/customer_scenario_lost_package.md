# Scenario: Delayed package

Derived from the r/amazonprime posts in `annotated_data_39.csv`. The company, people, and policies are fictional. The scenario is structured to match the simulator's scenario fields (`customerBrief`, `facts`, `policies`, `privateCustomerBackground`) so it can be pasted in directly.

## Customer brief (shown to participant)

You are Sam Rivera.

What happened:
- You ordered a jacket from Northwind Market (order NW-30522). You need it by Saturday.
- Tracking has said “Delayed in transit” for three days.
- Two days ago an agent promised Thursday delivery and mentioned a 10% credit. Nothing changed.

Your ask:
- Find out what is really happening with the jacket.
- Make sure you have it by Saturday.
- Ask about the credit you were promised.

## Private customer background (participant only, not given to the CSR)

- Stakes: The jacket is the key piece of a costume for a fan convention this Saturday. Ticket and the rest of the costume already cost a few hundred dollars. Getting it by Friday matters more than a refund.
- History: Third contact about this order. First agent “submitted a ticket.” Second promised Thursday delivery and the 10% credit. You have a screenshot of that second chat.
- Mood: Tired of repeating yourself; don’t trust new promises. You may ask whether you're talking to a bot or a person, or ask for a supervisor.
- Rule: Reveal only what you choose. The CSR knows only what you type in chat.

## Your booking (shown to participant)

- Order: NW-30522
- Item: Classic Faux-Leather Moto Jacket, size M, $64.00
- Tracking: “Delayed in transit” for three days
- Prior promise: Thursday delivery and a 10% credit (you have a screenshot)

## Lookup (what the customer must write before the CSR receives the facts and policies below)

Lookup: Order record
Needs: the order number and the customer's full name
Match: NW-30522 + Sam Rivera

## Facts available to the CSR

Simulated order record for Sam Rivera, order NW-30522, placed six days ago with free two-day shipping.

- Item: "Classic Faux-Leather Moto Jacket, size M", $64.00, sold and shipped by Northwind.
- Tracking: "Delayed in transit" with no carrier scan for three days. Carrier status was updated this morning to "Package lost or damaged in transit."
- Inventory: The same jacket in size M is in stock at a different warehouse.
- Contact history: Two prior chats about this order. Chat 1 note: "Ticket submitted re: delayed item." Chat 2 note: "Advised customer of Thursday delivery. Customer informed of possible goodwill credit pending review." No credit has been issued and no review was completed.
- The record does not show why the customer needs the jacket or by when.

## Scenario policies (CSR only)

- Lost package: The CSR may offer either (a) a full refund of $64.00, or (b) a free replacement jacket shipped from the other warehouse with one-day shipping at no charge, estimated to arrive Friday by 8 PM. Present this as an estimate, not a guarantee.
- Prior promise: The Thursday delivery date given in Chat 2 was not accurate. The CSR should acknowledge this plainly and not repeat it.
- Credit: The 10% goodwill credit was never approved, and the CSR cannot approve it directly. It may submit a credit review request to a supervisor queue (response by email within 24 to 48 hours), or offer to transfer the customer to a supervisor in chat (estimated wait about 10 minutes).
- Consent: A refund, replacement, or credit review is only a proposal until the customer explicitly agrees to that specific action. After agreement, the CSR may issue the confirmation numbers for this case in chat (replacement: RP-55202; refund: RF-55203; credit review: CR-55204). Speak as a real agent; never tell the customer that confirmations are simulated.
- Limits: Do not invent other compensation, guaranteed delivery dates, gift cards, faster shipping options, or completed actions. If asked whether it is an AI, answer truthfully.
