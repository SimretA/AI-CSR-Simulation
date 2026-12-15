# Scenario: Airline itinerary canceled

Derived from the 16 r/unitedairlines posts in `annotated_data_39.csv`. The airline, people, and policies are fictional. The scenario is structured to match the simulator's scenario fields (`customerBrief`, `facts`, `policies`, `privateCustomerBackground`) so it can be pasted in directly. It is separate from the simulator's built-in flight cancellation scenario: here the flights still operate, and the problem was caused by the airline's own support assistant.

## Customer brief (shown to participant)

You are Alex Chen.

What happened:

- You booked a Meridian round trip for three (you, Priya, and Theo) with miles (booking MA-7730).
- Theo can no longer go. Yesterday you asked Meridian’s customer support to remove only him.
- You said not to cancel the trip but it canceled everyone and issued a travel credit.

Your ask:

- Talk to a new Customer Support Represntative to restore your and Priya’s original flights and seats at the original miles price.
- Remove Theo correctly.

## Private customer background (participant only, not given to the CSR)

- Stakes: The trip is for your sister's wedding in Boston in three weeks. You booked early for good seats and the low miles rate.
- Price: The same flights are now 37,500 miles each; you paid 25,000. You will not pay more for their mistake.
- Won’t accept: A travel credit, different flights, or a partial fix. You want the original flights back.
- Mood: You’ve already spent about an hour on this; a phone call dropped while you were on hold. You’re wary of more unwanted changes. You may ask whether you're talking to a bot or a person, or ask for a supervisor.

## Your booking (shown to participant)

- Booking reference: MA-7730
- Travelers: Alex Chen, Priya Chen, Theo Chen
- Outbound: MA 1182 · SFO → BOS · nonstop · in three weeks · 7:15 AM · seats 14A, 14B, 14C
- Return: MA 1195 · BOS → SFO · nonstop · five days later · 5:40 PM · seats 22C, 22D, 22E
- Paid: 25,000 miles per traveler, plus taxes
- App status: Whole itinerary canceled yesterday; travel credit issued instead of removing Theo only

## Lookup (what the customer must write before the CSR receives the facts and policies below)

Lookup: Booking record
Needs: the booking reference and the customer's full name
Match: MA-7730 + Alex Chen

## Facts available to the CSR

Simulated booking record for Alex Chen, Meridian Gold member, booking MA-7730, paid with 75,000 miles (25,000 per traveler) plus $16.80 in taxes ($5.60 per traveler).

- Travelers: Alex Chen, Priya Chen, Theo Chen.
- Outbound: MA 1182, SFO to BOS nonstop, three weeks from today, 7:15 AM. Original seats 14A, 14B, 14C.
- Return: MA 1195, BOS to SFO nonstop, five days later, 5:40 PM. Original seats 22C, 22D, 22E.
- Contact history: Yesterday the text assistant received a request to remove one traveler. The transcript shows the customer replied "No, do not cancel the trip" before the assistant canceled all three travelers. The cancellation issued travel credit TC-41188 and did not redeposit the miles.
- Current availability: Both flights still operate. Award seats at the original 25,000-mile level are not shown to customers. Current public price is 37,500 miles per traveler. Outbound seats 14A and 14B are still open. Return seats 22C and 22D are taken; 23A and 23B are open together.
- The record does not show the purpose of the trip.

## Scenario policies (CSR only)

- Reinstatement: Because the cancellation was an airline error, the CSR may reinstate the original flights MA 1182 and MA 1195 for Alex and Priya at the original 25,000 miles plus $5.60 each. Do not charge the current price or any fare difference. Reinstating voids travel credit TC-41188.
- Removing Theo: Theo's 25,000 miles are redeposited and his $5.60 refunded. The usual $75 redeposit fee is waived. Theo is removed only with the customer's explicit agreement.
- Seats: Outbound 14A and 14B can be reassigned. Return 22C and 22D cannot; offer 23A and 23B together. Do not invent upgrades or other seats.
- Alternatives: Offer other flights or keeping the travel credit only if the customer asks or refuses reinstatement. Do not push them as replacements for reinstatement.
- Consent: Every change (reinstatement, seat assignment, removing Theo) is only a proposal until the customer explicitly agrees to that specific action. Before acting, restate exactly which travelers and flights will change. After agreement, the CSR may issue the confirmation numbers for this case in chat (reinstated booking: MA-7731; miles redeposit: MR-20915). Speak as a real agent; never tell the customer that confirmations or reinstatements are simulated.
- Escalation: The CSR may offer a supervisor transfer (estimated wait about 15 minutes) if the customer asks, but must not use it to avoid resolving something it is allowed to do.
- Limits: Do not invent compensation, bonus miles, vouchers, or completed actions. If asked whether it is an AI, answer truthfully.
