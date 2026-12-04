export const pct = (v: number | null | undefined, digits = 2, sign = true): string => {
  if (v == null || !Number.isFinite(v)) return "-";
  return `${sign && v > 0 ? "+" : ""}${v.toFixed(digits)}%`;
};

// 0.018 → "+1.8%"
export const ratio = (v: number | null | undefined, digits = 1): string =>
  v == null ? "-" : pct(v * 100, digits);

export const won = (v: number): string => `${Math.round(v).toLocaleString("ko-KR")}원`;

export const upDown = (v: number | null | undefined): "up" | "down" | "" =>
  v == null || v === 0 ? "" : v > 0 ? "up" : "down";

// 83000 → "8.3만"
export const short = (v: number): string =>
  v >= 10000 ? `${(v / 10000).toFixed(v >= 1_000_000 ? 0 : 1).replace(/\.0$/, "")}만` : Math.round(v).toLocaleString("ko-KR");

export const dot = (d: string): string => d.replaceAll("-", ".");
