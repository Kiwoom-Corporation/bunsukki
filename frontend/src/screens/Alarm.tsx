import { useState } from "react";
import { Avatar, TopBar } from "../components/bits";
import { ago, isToday, type Notice } from "../notices";

// 알림: 전체 / 안 읽음 · 오늘 / 이전. 누르면 읽음 처리하고 해당 화면으로.
export default function Alarm({ notices, read, onRead, onReadAll, onOpen, onBack }: {
  notices: Notice[];
  read: Set<string>;
  onRead: (id: string) => void;
  onReadAll: () => void;
  onOpen: (n: Notice) => void;
  onBack: () => void;
}) {
  const [only, setOnly] = useState(false);
  const unread = notices.filter((n) => !read.has(n.id));
  const list = only ? unread : notices;
  const today = list.filter((n) => isToday(n.at));
  const before = list.filter((n) => !isToday(n.at));

  const group = (title: string, xs: Notice[]) =>
    xs.length > 0 && (
      <>
        <h3 className="al-sec">{title}</h3>
        <div className="al-card">
          {xs.map((n) => (
            <button key={n.id} className="al-it" onClick={() => { onRead(n.id); onOpen(n); }}>
              <Avatar character={n.character} size={38} />
              <span className="tx">
                <b>{n.title}{!read.has(n.id) && <i className="new" aria-label="안 읽음" />}</b>
                <small>{n.body}</small>
              </span>
              <time>{ago(n.at)}</time>
            </button>
          ))}
        </div>
      </>
    );

  return (
    <section className="screen alarm">
      <TopBar title="알림" onBack={onBack}
              right={<button className="text-btn blue" onClick={onReadAll} disabled={!unread.length}>모두 읽기</button>} />
      <div className="al-chips">
        <button className={only ? "" : "on"} onClick={() => setOnly(false)}>전체</button>
        <button className={only ? "on" : ""} onClick={() => setOnly(true)}>안 읽음 {unread.length}</button>
      </div>
      {group("오늘", today)}
      {group("이전", before)}
      {list.length === 0 && <p className="al-empty">{only ? "안 읽은 알림이 없어요" : "아직 알림이 없어요"}</p>}
    </section>
  );
}
