export type NutritionUnit = 'g' | 'ml' | 'serving';

export function groupPhotoIndexes(groups: string[]): number[][] {
  const order: string[] = [];
  const result = new Map<string, number[]>();
  groups.forEach((raw, index) => {
    const key = raw.trim() || 'group-1';
    if (!result.has(key)) {
      order.push(key);
      result.set(key, []);
    }
    result.get(key)?.push(index);
  });
  return order.map((key) => result.get(key) ?? []);
}

export function conversionRatio(input: {
  amount: number;
  unit: NutritionUnit;
  basisAmount: number;
  basisUnit: NutritionUnit;
  density?: number | null;
  servingWeight?: number | null;
  servingVolume?: number | null;
}): number | null {
  const { amount, unit, basisAmount, basisUnit, density, servingWeight, servingVolume } = input;
  if (amount <= 0 || basisAmount <= 0) return null;
  if (unit === basisUnit) return amount / basisAmount;
  if (unit === 'ml' && basisUnit === 'g' && density) return amount * density / basisAmount;
  if (unit === 'g' && basisUnit === 'ml' && density) return amount / density / basisAmount;
  if (unit === 'g' && basisUnit === 'serving' && servingWeight) return amount / servingWeight / basisAmount;
  if (unit === 'ml' && basisUnit === 'serving' && servingVolume) return amount / servingVolume / basisAmount;
  return null;
}

export function formatMealAmount(amount: number, unit: NutritionUnit, actualWeight?: number | null): string {
  const label = unit === 'serving' ? `${amount}份` : `${amount}${unit}`;
  return actualWeight && unit !== 'g' ? `${label}（实重 ${actualWeight}g）` : label;
}
