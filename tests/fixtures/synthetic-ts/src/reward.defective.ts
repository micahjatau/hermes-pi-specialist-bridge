export function calculateRewardDefective(baseCents: number, rateBps: number): number {
  if (!Number.isSafeInteger(baseCents) || baseCents < 0) throw new RangeError("invalid baseCents");
  if (!Number.isSafeInteger(rateBps) || rateBps < 0 || rateBps > 10_000) throw new RangeError("invalid rateBps");
  // Deliberate fixture defect: product policy requires floor, not nearest-cent rounding.
  return Math.round((baseCents * rateBps) / 10_000);
}
