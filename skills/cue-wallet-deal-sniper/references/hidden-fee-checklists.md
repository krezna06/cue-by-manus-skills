# Hidden-Fee & Verification Checklists (Cue by Manus)

Never trust search-card headline prices. Advance to the pre-payment summary page (without submitting payment) and populate every applicable fee key before running `scripts/deal_auditor.py compare`.

## 1. Hotels & Short-Term Stays
- `tax`: local occupancy / city / VAT taxes (often excluded in US/Japan/EU search grids)
- `resort_fee` / `destination_fee`: mandatory nightly property charges payable at check-in
- `cleaning_fee` & `service_fee`: critical on vacation rentals
- `parking_fee` / `breakfast_fee`: if required by user's Dream preferences
- **Cancellation trap**: Verify exact local timezone cutoff date/hour and whether "free cancellation" still locks a non-refundable deposit.

## 2. Flights
- `carry_on_fee` / `checked_bag_fee`: basic-economy fares often exclude overhead bin bags
- `seat_selection_fee`: required if user Dream profile enforces aisle/window seats
- `payment_surcharge`: card processing fees on regional carriers
- **Layover trap**: Flag self-transfer tickets (separate PNR) and airport switches (e.g., HND -> NRT) inside `tags` or disqualify them.

## 3. Event & Offsite Venues
- **Seating layout trap**: Always verify capacity specifically for the requested layout (`classroom`, `boardroom`, `u_shape`, `banquet`, `theater`) — never substitute theater capacity for classroom capacity. Pass `--min-layout-capacity classroom:<N>`.
- `service_charge` (often 18–22%), `av_equipment_fee`, `fb_minimum` (food & beverage minimum), `overtime_fee`.

## 4. E-Commerce & Local Delivery
- `shipping`, `import_duty`, `platform_service_fee`, `small_order_fee`, `restocking_fee`.
- Verify seller authenticity (fulfilled by authorized retailer vs. unrated third-party marketplace) and exact return window before staging Cue Wallet checkout.

## 5. Candidate JSON Input Example

```json
[
  {
    "id": "hotel-a",
    "name": "Shinjuku Quiet Stay",
    "vendor": "Trip.com",
    "currency": "USD",
    "base_price": "510.00",
    "fees": { "tax": "68.40", "city_fee": "40.00" },
    "discount": "0.00",
    "free_cancellation": true,
    "tags": ["wifi", "gym", "non_smoking"],
    "capacity_by_layout": { "classroom": 36, "theater": 80 },
    "source_url": "https://www.trip.com/hotels/example-a",
    "verified_at": "2026-11-28T10:15:00Z"
  }
]
```
