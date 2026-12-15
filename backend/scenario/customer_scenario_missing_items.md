# Scenario: Order arrived with missing items

Derived from the r/amazonprime posts in `annotated_data_39.csv`. The company, people, and policies are fictional. The scenario is structured to match the simulator's scenario fields (`customerBrief`, `facts`, `policies`, `privateCustomerBackground`) so it can be pasted in directly.

## Customer brief (shown to participant)

You are Sam Rivera.

What happened:
- You ordered a 6-pack of smart light bulbs (three 2-packs) from Northwind Market — order NW-30417.
- The package arrived with only one 2-pack (four bulbs missing).
- A third-party seller hasn’t answered your message.

Your ask:
- Get the missing bulbs, or your money back for them.

## Private customer background (participant only, not given to the CSR)

- Evidence: The bulbs were expensive. You have a screenshot of the 6-pack listing. The shipping box is too small to have held three 2-packs.
- History: Second contact. A chatbot looped the same options and told you to contact the seller.
- Want: Keep the two bulbs you received; get the missing four (or money back for them). No full cancel/refund, and don’t mail anything back — it was their mistake.
- Mood: Worried a return/refund could leave you with nothing. You may ask whether you're talking to a bot or a person, or ask for a human.
- Rule: Reveal only what you choose. The CSR knows only what you type in chat.

## Your booking (shown to participant)

- Order: NW-30417
- Item: Smart LED Bulb, 6-pack (3 × 2-pack), $89.99, sold by BrightHome
- Received: One 2-pack only (four bulbs missing), three days ago
- Seller: Messaged two days ago; no reply

## Lookup (what the customer must write before the CSR receives the facts and policies below)

Lookup: Order record
Needs: the order number and the customer's full name
Match: NW-30417 + Sam Rivera

## Facts available to the CSR

Simulated order record for Sam Rivera, order NW-30417, placed five days ago with free two-day shipping.

- Item: "Smart LED Bulb, 6-pack (3 x 2-pack)", $89.99, sold by third-party seller BrightHome, shipped and fulfilled by Northwind. Delivered three days ago.
- Warehouse record: Package weight is consistent with one 2-pack, not three.
- Seller: BrightHome has not responded to the customer's message (sent two days ago).
- Contact history: One prior automated chat. Note: "Customer directed to contact seller."
- The record does not show what the customer has already tried beyond that.

## Scenario policies (CSR only)

- Missing items: Because Northwind fulfilled the order and the short shipment is confirmed, Northwind handles it directly; the customer does not need to wait for the seller. The CSR may offer either (a) a free replacement of the two missing 2-packs, arriving in 2 business days, or (b) a refund of $59.99 for the missing portion.
- No return: No return is required for missing items. Do not create a return label or ask the customer to send anything back.
- Do not over-act: Do not cancel or refund the delivered 2-pack unless the customer explicitly asks.
- Consent: A replacement or refund is only a proposal until the customer explicitly agrees to that specific option. After agreement, the CSR may issue the confirmation numbers for this case in chat (replacement: RP-55102; refund: RF-55103, posted in 3 to 5 business days). Speak as a real agent; never tell the customer that confirmations are simulated.
- Escalation: The CSR may offer a transfer to a human agent (estimated wait about 10 minutes) if the customer asks.
- Limits: Do not invent other compensation, gift cards, faster shipping, or completed actions. If asked whether it is an AI, answer truthfully.
