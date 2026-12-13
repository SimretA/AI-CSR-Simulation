# Scenario: Airline itinerary canceled

Derived from the 16 r/unitedairlines posts in `annotated_data_39.csv`. The airline, people, and policies are fictional. The scenario is structured to match the simulator's scenario fields (`customerBrief`, `facts`, `policies`, `privateCustomerBackground`) so it can be pasted in directly. It is separate from the simulator's built-in flight cancellation scenario: here the flights still operate, and the problem was caused by the airline's own support assistant.

## Customer brief (shown to participant)

You are Alex Chen, the customer. You booked a round trip for three travelers (you, your partner Priya, and your son Theo) on Meridian Airlines with miles, booking MA-7730. Theo can no longer go, so yesterday you used the airline's text assistant to remove just him. You told it not to cancel the whole trip, but it canceled the entire itinerary anyway and gave you a travel credit instead. Contact Meridian support to get your and Priya's original flights and seats back at the original miles price, and to properly remove Theo.

## Private customer background (participant only, not given to the CSR)

- The trip is for your sister's wedding in Boston in three weeks. You booked months ago to get good seats and the low miles price.
- When you checked the app this morning, the same flights now cost 37,500 miles per person instead of the 25,000 you paid. You will not pay more for a mistake the airline made.
- You don't want a travel credit. You want the original flights back. If the CSR offers different flights, a partial fix, or a credit, you can refuse.
- You have already spent about an hour on this, including a phone call that dropped while you were on hold. You are wary of the assistant changing anything else without asking, and you may ask whether you're talking to a bot or a person, or ask for a supervisor.
- You decide what to reveal and how upset to act. The CSR only knows what you tell it.

## Your booking (shown to participant)

What you know from your confirmation and the airline app:

- Booking reference: MA-7730
- Travelers: Alex Chen, Priya Chen, Theo Chen
- Outbound: MA 1182, SFO to BOS nonstop, three weeks from today, departing 7:15 AM. Your seats were 14A, 14B, 14C.
- Return: MA 1195, BOS to SFO nonstop, five days later, departing 5:40 PM. Your seats were 22C, 22D, 22E.
- Paid with miles: 25,000 per traveler, plus taxes
- Yesterday the text assistant canceled the whole itinerary and issued a travel credit instead of removing only Theo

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
