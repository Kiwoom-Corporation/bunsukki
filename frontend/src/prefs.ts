// 이 브라우저에만 저장하는 사용자 설정: 즐겨찾기한 영웅 · 읽은 알림 · 계좌를 연결(분석)한 시각
const FAVS = "hero-style:favs";
const READ = "hero-style:read";
const ADDED = "hero-style:added";

function load<T>(key: string, fallback: T): T {
  try {
    const v = localStorage.getItem(key);
    return v == null ? fallback : (JSON.parse(v) as T);
  } catch {
    return fallback;
  }
}
function save(key: string, v: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(v));
  } catch {
    /* 저장 불가 환경 */
  }
}

// 즐겨찾기: 형 key 목록. 한 번도 고른 적 없으면 null (→ 화면에서는 내 영웅들을 기본으로 보여 줌)
export const loadFavs = (): string[] | null => load<string[] | null>(FAVS, null);
export const saveFavs = (keys: string[]) => save(FAVS, keys);

export const loadRead = (): string[] => load<string[]>(READ, []);
export const saveRead = (ids: string[]) => save(READ, ids.slice(-300));

export const loadAdded = (): Record<string, number> => load<Record<string, number>>(ADDED, {});
export const markAdded = (id: string) => save(ADDED, { ...loadAdded(), [id]: Date.now() });
