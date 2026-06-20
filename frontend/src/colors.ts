const PALETTE: Record<string, string> = {
  Person: '#4FC3F7',
  Politician: '#0288D1',
  Executive: '#01579B',
  Organization: '#FFB74D',
  Bank: '#F57C00',
  Location: '#81C784',
  Contract: '#BA68C8',
  Statement: '#FFEB3B',
  Community: '#2DD4BF',
};

const FALLBACK_COLORS = ['#90CAF9', '#FFAB91', '#A5D6A7', '#CE93D8', '#FFD54F', '#80CBC4'];

export function colorForLabel(label: string | null | undefined): string {
  if (!label) return '#9CA3AF';
  if (PALETTE[label]) return PALETTE[label];
  let hash = 0;
  for (let i = 0; i < label.length; i++) hash = (hash * 31 + label.charCodeAt(i)) >>> 0;
  return FALLBACK_COLORS[hash % FALLBACK_COLORS.length];
}
