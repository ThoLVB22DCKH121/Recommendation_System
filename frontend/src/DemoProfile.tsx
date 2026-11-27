import { createContext, useContext, useRef, useState, type ReactNode } from 'react';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faUser, faRightFromBracket } from '@fortawesome/free-solid-svg-icons';
import { useResource } from './useResource';

const ProfileContext = createContext<{
  userId: string; selectUser: (value: string) => void;
  enabled: boolean; loading: boolean; error?: Error; retry: () => void;
} | null>(null);

export function DemoProfileProvider({ children }: { children: ReactNode }) {
  const settings = useResource<{ enabled: boolean }>('/api/recommendations/demo-settings');
  const [userId, setUserId] = useState(() => {
    try { return sessionStorage.getItem('gameshelf-demo-user') || ''; } catch { return ''; }
  });
  function selectUser(value: string) {
    setUserId(value);
    try {
      if (value) sessionStorage.setItem('gameshelf-demo-user', value);
      else sessionStorage.removeItem('gameshelf-demo-user');
    } catch { /* The current session still works when storage is unavailable. */ }
  }
  return <ProfileContext.Provider value={{ userId: settings.data?.enabled ? userId : '', selectUser,
    enabled: settings.data?.enabled ?? false, loading: !settings.data && !settings.error,
    error: settings.error, retry: settings.retry }}>{children}</ProfileContext.Provider>;
}

export function useDemoProfile() {
  const profile = useContext(ProfileContext);
  if (!profile) throw new Error('DemoProfileProvider is required');
  return profile;
}

export function UserMenu() {
  const profile = useDemoProfile();
  const trigger = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  function close() {
    panel.current?.hidePopover();
    trigger.current?.focus();
  }
  return <>
    <button ref={trigger} className="user-trigger" aria-label="Tài khoản" title={profile.userId ? 'Đổi người dùng' : 'Tài khoản'} popoverTarget="user-panel">
      <FontAwesomeIcon icon={faUser} aria-hidden="true" />{profile.userId && <span className="user-label">Hồ sơ demo</span>}
    </button>
    <div ref={panel} id="user-panel" popover="auto" className="user-panel" role="dialog" aria-label="Tài khoản" onToggle={event => setOpen(event.currentTarget.matches(':popover-open'))}>
      <h2>{profile.userId ? 'Hồ sơ đang dùng' : 'Chào bạn'}</h2>
      {profile.loading ? <p role="status">Đang tải…</p> : profile.error ? <><p role="alert">Chưa tải được hồ sơ.</p><button onClick={profile.retry}>Thử lại</button></>
        : profile.enabled ? <>
          {profile.userId && <p className="demo-user">{profile.userId}</p>}
          <p className="muted">Hồ sơ demo từ dữ liệu Amazon, không phải tài khoản đăng nhập.</p>
          {open && <UserPicker onSelect={value => { profile.selectUser(value); close(); }} current={profile.userId} />}
          {profile.userId && <button className="logout-button" onClick={() => { profile.selectUser(''); close(); }}><FontAwesomeIcon icon={faRightFromBracket} aria-hidden="true" /> Đăng xuất</button>}
        </> : <p className="muted">Bạn đang khám phá với tư cách khách.</p>}
    </div>
  </>;
}

function UserPicker({ onSelect, current }: { onSelect: (value: string) => void; current: string }) {
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [offset, setOffset] = useState(0);
  const params = new URLSearchParams({ q: query, offset: String(offset) });
  const { data, error, retry } = useResource<{ users: string[]; total: number; next_offset: number | null }>(`/api/recommendations/demo-users?${params}`);
  return <div className="user-picker">
    <form onSubmit={event => { event.preventDefault(); setQuery(search.trim()); setOffset(0); }}>
      <label>Tìm người dùng<input type="search" value={search} maxLength={100} onChange={event => setSearch(event.target.value)} placeholder="Tìm theo user_id" /></label>
      <button type="submit">Tìm</button>
    </form>
    {error ? <div role="alert"><p>Chưa tải được danh sách người dùng.</p><button onClick={retry}>Thử lại danh sách</button></div>
      : !data ? <p role="status">Đang tải người dùng…</p>
      : <>
        <p className="muted" role="status">{data.total.toLocaleString('vi-VN')} người dùng</p>
        <div className="user-options" key={`${query}:${offset}`} role="group" aria-label="Chọn người dùng">
          {data.users.map(user => <button key={user} aria-pressed={user === current} onClick={() => onSelect(user)}>{user}</button>)}
          {!data.users.length && <p>Không tìm thấy người dùng.</p>}
        </div>
        {(offset > 0 || data.next_offset !== null) && <div className="user-pages">
          <button disabled={offset === 0} onClick={() => setOffset(value => Math.max(0, value - 50))}>Trước</button>
          <span>{offset + 1}–{offset + data.users.length}</span>
          <button disabled={data.next_offset === null} onClick={() => setOffset(data.next_offset!)}>Sau</button>
        </div>}
      </>}
  </div>;
}
