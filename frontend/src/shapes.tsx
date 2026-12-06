// 형(key)별 대표 선 모양: 자세히 보기 · 마이페이지 즐겨찾기 카드에서 같이 쓴다
// 형(선 모양)별 대표 모양: 20거래일 흐름을 0(아래)~1(위)로 그린 그림. 실제 가격이 아니라 모양 설명용.
export const SHAPE_LINES: Record<string, number[]> = {
  breakout:   [.22, .26, .2, .25, .21, .27, .22, .24, .2, .26, .23, .25, .21, .26, .24, .3, .45, .66, .85, 1],
  stair_up:   [0, .08, .14, .14, .16, .3, .38, .4, .4, .42, .55, .62, .64, .63, .66, .8, .88, .9, .9, .92],
  rest_top:   [0, .1, .2, .32, .45, .58, .7, .8, .88, .92, .9, .93, .89, .92, .9, .93, .9, .92, .91, .92],
  v:          [1, .9, .8, .68, .56, .44, .32, .2, .1, 0, .1, .22, .34, .46, .58, .68, .78, .86, .92, .96],
  u:          [1, .82, .64, .48, .34, .22, .13, .07, .03, 0, .01, .04, .09, .17, .28, .42, .57, .72, .85, .95],
  crash_base: [1, .97, .95, .7, .42, .2, .1, .06, .09, .05, .08, .04, .07, .05, .08, .05, .07, .06, .08, .07],
  spike_back: [.2, .22, .19, .23, .21, .24, .45, .75, 1, .82, .6, .45, .36, .3, .27, .25, .26, .24, .25, .24],
  mountain:   [.1, .2, .32, .45, .58, .7, .82, .92, 1, .97, .9, .8, .68, .56, .44, .33, .23, .15, .11, .1],
  slide_stop: [1, .92, .85, .76, .68, .6, .51, .43, .35, .27, .2, .14, .1, .07, .06, .05, .06, .05, .06, .05],
  breakdown:  [.8, .76, .81, .77, .8, .76, .79, .77, .81, .78, .8, .77, .79, .76, .7, .55, .36, .18, .06, 0],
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
      <path d={shapePath(v, width, height, 12, Math.max(8, height * 0.16))} fill="none" stroke="#3182f6"
            strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

// 형 이름에서 끝의 '형'을 뗀 모양 설명 (예: 횡보 후 급등형 → 횡보 후 급등)
export const shapeLabel = (name: string) => name.replace(/형$/, "");
