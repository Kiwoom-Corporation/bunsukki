// 형(key)별 대표 선 모양: 자세히 보기 · 마이페이지 즐겨찾기 카드에서 같이 쓴다
// 형(선 모양)별 대표 모양: 20거래일 흐름을 0(아래)~1(위)로 그린 그림. 실제 가격이 아니라 모양 설명용.
// 형 9개의 템플릿 선 (similar_chart/data/pattern_templates.json 의 shape 를 0~1로 옮긴 값)
export const SHAPE_LINES: Record<string, number[]> = {
  hold_high:  [0, 0.07, 0.17, 0.29, 0.39, 0.5, 0.6, 0.69, 0.77, 0.83, 0.88, 0.91, 0.93, 0.93, 0.92, 0.92, 0.93, 0.95, 0.97, 1], // 관우 · 급등 후 고점 유지형
  late_surge: [0, 0.02, 0.06, 0.08, 0.09, 0.08, 0.07, 0.07, 0.08, 0.1, 0.13, 0.19, 0.26, 0.34, 0.44, 0.55, 0.67, 0.79, 0.91, 1], // 사마의 · 긴 잠복 후 급등형
  spike_back: [0.44, 0.54, 0.69, 0.83, 0.94, 0.99, 1, 0.97, 0.91, 0.8, 0.67, 0.52, 0.38, 0.24, 0.11, 0.03, 0, 0.01, 0.07, 0.12], // 초선 · 급등 후 되돌림형
  u:          [0.74, 0.65, 0.54, 0.42, 0.29, 0.17, 0.08, 0.03, 0, 0, 0.05, 0.14, 0.27, 0.44, 0.6, 0.75, 0.86, 0.94, 0.99, 1], // 유비 · U자 반등형
  mountain:   [0, 0.04, 0.11, 0.22, 0.35, 0.51, 0.65, 0.78, 0.9, 0.98, 1, 0.97, 0.9, 0.82, 0.7, 0.57, 0.44, 0.3, 0.19, 0.1], // 동탁 · 산 모양형
  v:          [0.96, 0.98, 1, 0.99, 0.91, 0.78, 0.63, 0.47, 0.32, 0.18, 0.08, 0.02, 0, 0.03, 0.11, 0.22, 0.34, 0.48, 0.63, 0.74], // 조조 · 막판 V자 반등형
  surge_drop: [0.24, 0.17, 0.08, 0.02, 0, 0.04, 0.12, 0.24, 0.38, 0.52, 0.66, 0.78, 0.88, 0.96, 1, 1, 0.96, 0.9, 0.8, 0.7], // 여포 · 늦은 급등 후 급락형
  crash_base: [1, 0.92, 0.82, 0.7, 0.58, 0.47, 0.37, 0.29, 0.21, 0.14, 0.09, 0.07, 0.07, 0.09, 0.08, 0.07, 0.06, 0.05, 0.03, 0], // 제갈량 · 급락 후 바닥다지기형
  breakdown:  [1, 0.97, 0.93, 0.92, 0.91, 0.92, 0.92, 0.94, 0.94, 0.91, 0.85, 0.78, 0.7, 0.61, 0.51, 0.39, 0.28, 0.18, 0.08, 0], // 장비 · 횡보 후 급락형
};


// 대표 모양을 부드러운 곡선 path 로 (점 사이 중간점을 지나는 2차 베지어)
export function shapePath(v: number[], W: number, H: number, px: number, py: number): string {
  const X = (i: number) => px + ((W - 2 * px) * i) / (v.length - 1);
  const Y = (y: number) => py + (1 - y) * (H - 2 * py);
  let d = `M${X(0)} ${Y(v[0])}`;
  for (let i = 1; i < v.length - 1; i++) {
    const mx = (X(i) + X(i + 1)) / 2, my = (Y(v[i]) + Y(v[i + 1])) / 2;
    d += ` Q${X(i).toFixed(1)} ${Y(v[i]).toFixed(1)} ${mx.toFixed(1)} ${my.toFixed(1)}`;
  }
  return d + ` L${X(v.length - 1)} ${Y(v[v.length - 1])}`;
}

// 대표 모양 선 하나 (상자 없이)
export function ShapeLine({ shapeKey, height = 110, width = 300, strokeWidth = 2.4 }: {
  shapeKey: string; height?: number; width?: number; strokeWidth?: number;
}) {
  const v = SHAPE_LINES[shapeKey];
  if (!v) return null;
  return (
    <svg viewBox={`0 0 ${width} ${height}`} width="100%" aria-hidden style={{ display: "block" }}>
      <path d={shapePath(v, width, height, 12, Math.max(8, height * 0.16))} fill="none" stroke="#302746"
            strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

// 형 이름에서 끝의 '형'을 뗀 모양 설명 (예: 횡보 후 급등형 → 횡보 후 급등)
export const shapeLabel = (name: string) => name.replace(/형$/, "");
