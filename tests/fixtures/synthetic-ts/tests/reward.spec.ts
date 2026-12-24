import { calculateReward } from "../src/reward";
import { calculateRewardDefective } from "../src/reward.defective";

function equal(actual: number, expected: number, label: string): void {
  if (actual !== expected) throw new Error(`${label}: expected ${expected}, got ${actual}`);
}
function throws(action: () => number, label: string): void {
  let threw = false;
  try { action(); } catch { threw = true; }
  if (!threw) throw new Error(`${label}: expected rejection`);
}

// The known defect is demonstrably wrong on a half-cent result.
equal(calculateRewardDefective(1, 5_000), 1, "defect reproduction");
if (calculateRewardDefective(1, 5_000) === calculateReward(1, 5_000)) {
  throw new Error("known rounding defect was not distinguished from corrected implementation");
}

equal(calculateReward(101, 5_000), 50, "floor 50.5 cents");
equal(calculateReward(1, 5_000), 0, "floor half cent");
equal(calculateReward(999, 10_000), 999, "full rate");
equal(calculateReward(0, 10_000), 0, "zero base");
equal(calculateReward(Number.MAX_SAFE_INTEGER, 10_000), Number.MAX_SAFE_INTEGER, "maximum safe result");
throws(() => calculateReward(-1, 1), "negative base");
throws(() => calculateReward(1.5, 1), "fractional base");
throws(() => calculateReward(1, -1), "negative rate");
throws(() => calculateReward(1, 10_001), "rate above 100 percent");
throws(() => calculateReward(1, 1.5), "fractional rate");

console.log("Synthetic TypeScript checks passed; the sample defect is reproduced and corrected behavior is verified.");
