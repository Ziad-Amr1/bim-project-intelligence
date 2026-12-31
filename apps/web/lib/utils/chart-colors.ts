const FIXED_CATEGORY_SLOT: Record<string, number> = {
  Walls: 0,
  Doors: 1,
  Windows: 2,
  Slabs: 3,
  Columns: 4,
  Beams: 5,
};

export function categoryColorIndex(category: string): number {
  if (category in FIXED_CATEGORY_SLOT) return FIXED_CATEGORY_SLOT[category];
  let hash = 0;
  for (let i = 0; i < category.length; i += 1) {
    hash = (hash * 31 + category.charCodeAt(i)) >>> 0;
  }
  return hash % 6;
}

export function categoryColor(category: string, chartColors: string[]): string {
  return chartColors[categoryColorIndex(category) % chartColors.length];
}
