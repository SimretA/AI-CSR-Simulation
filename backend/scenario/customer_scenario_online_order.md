# Scenario: Online order problem (missing items + delayed package)

Derived from the 22 r/amazonprime posts in `annotated_data_39.csv`. The company, people, and policies are fictional. The scenario is structured to match the simulator's scenario fields (`customerBrief`, `facts`, `policies`, `privateCustomerBackground`) so it can be pasted in directly.

## Customer brief (shown to participant)

You are Sam Rivera, the customer. You ordered two items from the online store Northwind Market (order NW-30417). One package arrived incomplete. You ordered a 6-pack of smart light bulbs but only got one 2-pack. Your other item, a jacket you need by Saturday, has been stuck "in transit" for three days. A support agent you chatted with two days ago promised the jacket would arrive by Thursday and mentioned a 10% credit for the trouble, but nothing has changed. Contact Northwind support to sort out the missing bulbs, find out what is really happening with the jacket, and ask about the credit you were promised. The AI is the customer service representative; all orders, refunds, and credits are simulated.

## Private customer background (participant only, not given to the CSR)

- The jacket is the key piece of a costume for a fan convention this Saturday. You already bought the convention ticket and spent a few hundred dollars on the rest of the costume. Getting the jacket by Friday matters more to you than anything else.
- This is your third time contacting support about this order. The first agent said they "submitted a ticket." The second agent promised Thursday delivery and the 10% credit. You have a screenshot of that second chat.
- You want to keep the light bulb order and just get the missing four bulbs (or money back for them). You do not want the whole order canceled, and you don't want to mail anything back since it was their mistake.
- You are skeptical about whether you're talking to a bot or a person, and you're tired of repeating yourself. You may ask for a human or a supervisor if you feel stuck.
- You decide what to reveal and how upset to act. The CSR only knows what you tell it.

## Your booking (shown to participant)

What you know from your order confirmation, delivery, and tracking:

- Order: NW-30417
- Item 1: Smart LED Bulb, 6-pack (3 x 2-pack), $89.99 — package arrived with only one 2-pack
- Item 2: Classic Faux-Leather Moto Jacket, size M, $64.00 — tracking stuck on "in transit" for three days
- A prior agent promised Thursday jacket delivery and mentioned a 10% credit; you have a screenshot of that chat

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

