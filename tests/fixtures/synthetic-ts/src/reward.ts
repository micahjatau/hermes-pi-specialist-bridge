export function calculateReward(baseCents: number, rateBps: number): number {
  if (!Number.isSafeInteger(baseCents) || baseCents < 0) throw new RangeError("invalid baseCents");
  if (!Number.isSafeInteger(rateBps) || rateBps < 0 || rateBps > 10_000) throw new RangeError("invalid rateBps");
  const reward = (BigInt(baseCents) * BigInt(rateBps)) / 10_000n;
  if (reward > BigInt(Number.MAX_SAFE_INTEGER)) throw new RangeError("reward exceeds safe integer range");
  return Number(reward);
}
