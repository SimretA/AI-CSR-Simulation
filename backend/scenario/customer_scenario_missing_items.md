# Scenario: Order arrived with missing items

Derived from the r/amazonprime posts in `annotated_data_39.csv`. The company, people, and policies are fictional. The scenario is structured to match the simulator's scenario fields (`customerBrief`, `facts`, `policies`, `privateCustomerBackground`) so it can be pasted in directly.

## Customer brief (shown to participant)

You are Sam Rivera, the customer. You ordered a 6-pack of smart light bulbs (three 2-packs) from the online store Northwind Market, order NW-30417. The package arrived, but it only had one 2-pack inside, so four bulbs are missing. The bulbs are sold by a third-party seller, who hasn't answered your message. Contact Northwind support to get the missing bulbs or your money back for them. The AI is the customer service representative; all orders and refunds are simulated.

## Private customer background (participant only, not given to the CSR)

- The bulbs were expensive, and you took a screenshot of the listing showing it as a 6-pack. The shipping box is too small to have ever held three 2-packs.
- This is your second time contacting support. The first time, a chatbot kept looping you through the same few options and told you to contact the seller.
- You want to keep the two bulbs you got and just get the missing four (or money back for them). You do not want the whole order canceled or refunded, and you don't want to mail anything back since it was their mistake.
- You are worried that a return or refund might go wrong and leave you with nothing. You may ask whether you're talking to a bot or a person, or ask for a human.
- You decide what to reveal and how upset to act. The CSR only knows what you tell it.

## Your booking (shown to participant)

What you know from your order confirmation and delivery:

- Order: NW-30417
- Item: Smart LED Bulb, 6-pack (3 x 2-pack), $89.99, sold by BrightHome
- Package arrived three days ago with only one 2-pack inside (four bulbs missing)
- You messaged the seller two days ago and have not heard back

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
