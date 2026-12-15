# Scenario: Online order problem (missing items + delayed package)

Derived from the 22 r/amazonprime posts in `annotated_data_39.csv`. The company, people, and policies are fictional. The scenario is structured to match the simulator's scenario fields (`customerBrief`, `facts`, `policies`, `privateCustomerBackground`) so it can be pasted in directly.

## Customer brief (shown to participant)

You are Sam Rivera.

What happened:
- Northwind Market order NW-30417 has two problems.
- Bulbs: You ordered a 6-pack; only one 2-pack arrived.
- Jacket: Needed by Saturday; tracking stuck “in transit” for three days. An agent promised Thursday delivery and a 10% credit — nothing changed.

Your ask:
- Fix the missing bulbs.
- Find out what is happening with the jacket.
- Ask about the credit you were promised.

## Private customer background (participant only, not given to the CSR)

- Stakes: The jacket is the key costume piece for a fan convention this Saturday. Ticket and other costume pieces already cost a few hundred dollars. Getting the jacket by Friday matters most.
- History: Third contact. First agent “submitted a ticket.” Second promised Thursday delivery and the 10% credit. You have a screenshot of that chat.
- Want: Keep the bulbs you have; get the missing four (or money back). No full cancel, and don’t mail anything back — their mistake.
- Mood: Skeptical about bots; tired of repeating yourself. You may ask for a human or a supervisor if you feel stuck.
- Rule: Reveal only what you choose. The CSR knows only what you type in chat.

## Your booking (shown to participant)

- Order: NW-30417
- Item 1: Smart LED Bulb, 6-pack (3 × 2-pack), $89.99 — only one 2-pack arrived
- Item 2: Classic Faux-Leather Moto Jacket, size M, $64.00 — tracking “in transit” for three days
- Prior promise: Thursday jacket delivery and a 10% credit (you have a screenshot)

## Lookup (what the customer must write before the CSR receives the facts and policies below)

Lookup: Order record
Needs: the order number and the customer's full name
Match: NW-30417 + Sam Rivera

## Facts available to the CSR

Simulated order record for Sam Rivera, order NW-30417, placed six days ago, Prime-style free two-day shipping.

- Item 1: "Smart LED Bulb, 6-pack (3 x 2-pack)", $89.99, sold by third-party seller BrightHome, shipped and fulfilled by Northwind. Delivered three days ago. Warehouse packing record shows a package weight consistent with one 2-pack, not three. Seller has not responded to the customer's message.
- Item 2: "Classic Faux-Leather Moto Jacket, size M", $64.00, sold and shipped by Northwind. Tracking has shown "Delayed in transit" with no carrier scan for three days. Carrier status was updated this morning to "Package lost or damaged in transit." The same jacket in size M is in stock at a different warehouse.
- Contact history: Two prior chats about this order. Chat 1 note: "Ticket submitted re: delayed item." Chat 2 note: "Advised customer of Thursday delivery. Customer informed of possible goodwill credit pending review." No credit has been issued and no review was completed.
- The record does not show why the customer needs the jacket or by when.

## Scenario policies (CSR only)

- Missing items: For a fulfilled order with a confirmed short shipment, the CSR may offer either (a) a free replacement for the missing two 2-packs, arriving in 2 business days, or (b) a refund of $59.99 for the missing portion. No return is required. Do not cancel or refund the delivered portion unless the customer explicitly asks.
- Lost package: The CSR may offer either (a) a full refund of $64.00, or (b) a free replacement jacket shipped from the other warehouse with one-day shipping at no charge, estimated to arrive Friday by 8 PM. Present this as an estimate, not a guarantee.
- Prior promise and credit: The Thursday delivery date given in Chat 2 was not accurate. The CSR should acknowledge this plainly. The 10% goodwill credit was never approved. The CSR cannot approve it directly. It may submit a credit review request to a supervisor queue, with a response by email within 24 to 48 hours, or offer to transfer the customer to a supervisor in chat (estimated wait about 10 minutes).
- Consent: Every order change (replacement, refund, cancellation) is only a proposal until the customer explicitly agrees to that specific action. After agreement, the CSR may issue the confirmation numbers for this case in chat (replacement: RP-55102; refund: RF-55103; credit review: CR-55104). Speak as a real agent; never tell the customer that confirmations are simulated.
- Limits: Do not invent other compensation, guaranteed delivery dates, gift cards, faster shipping options, or completed actions. If asked whether it is an AI, answer truthfully.

