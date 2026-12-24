# Synthetic TypeScript reward requirement

This fixture is disposable and contains no customer or production data.

- Inputs are integer cents `baseCents` (safe integer, nonnegative) and integer `rateBps` (safe integer from 0 through 10,000 inclusive).
- A basis point is 1/10,000. Output cents are `floor(baseCents * rateBps / 10,000)`; fractional cents are always rounded down. Inputs are nonnegative, so this is also truncation toward zero.
- Return an integer safe Number of cents. Reject invalid inputs and reject any result outside JavaScript's safe-integer range.
- Example: 101 cents at 5,000 bps returns 50 cents; 1 cent at 5,000 bps returns 0.
- A known defective implementation uses `Math.round`, returning 1 for the latter case. The corrected implementation must use exact intermediate arithmetic and preserve the declared floor rule.
- Tests must cover representative values, fractional-cent boundaries, invalid inputs, max-safe input, and basis-point bounds.
