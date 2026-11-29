import { createContext, useContext, useRef, useState, type ReactNode } from 'react';
import { UserRound, LogOut } from 'lucide-react';
import { useResource } from './useResource';

const ProfileContext = createContext<{
  userId: string; selectUser: (value: string) => void;
  enabled: boolean; loading: boolean; error?: Error; retry: () => void;
} | null>(null);

/**
 * Chia sẻ hồ sơ demo và trạng thái cấu hình cho cây React.
 * Đầu vào: children: các phần tử con; đọc user_id từ sessionStorage.
 * Đầu ra: JSX Provider chứa userId, selectUser, enabled, loading, error, retry.
 */
export function DemoProfileProvider({ children }: { children: ReactNode }) {
  const settings = useResource<{ enabled: boolean }>('/api/recommendations/demo-settings');
  const [userId, setUserId] = useState(() => {
    try { return sessionStorage.getItem('gameshelf-demo-user') || ''; } catch { return ''; }
  });
  /**
   * Đổi hồ sơ hoặc đăng xuất trong phiên demo.
   * Đầu vào: value: user_id; chuỗi rỗng để đăng xuất.
   * Đầu ra: void; cập nhật React state và sessionStorage nếu bộ nhớ khả dụng.
   */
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

/**
 * Đọc hồ sơ dùng chung từ context.
 * Đầu vào: Không có tham số; phải nằm trong DemoProfileProvider.
 * Đầu ra: Trạng thái hồ sơ và các thao tác; ném Error nếu thiếu Provider.
 */
export function useDemoProfile() {
  const profile = useContext(ProfileContext);
  if (!profile) throw new Error('DemoProfileProvider is required');
  return profile;
}

/**
 * Hiển thị menu tài khoản và bộ chọn hồ sơ demo.
 * Đầu vào: Không có props; đọc context hồ sơ.
 * Đầu ra: JSX nút tài khoản và popover, gồm trạng thái tải/lỗi/khách.
 */
export function UserMenu() {
  const profile = useDemoProfile();
  const trigger = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  /**
   * Đóng menu và trả focus về nút tài khoản.
   * Đầu vào: Không có tham số; dùng refs panel và trigger.
   * Đầu ra: void; đóng popover và cập nhật focus bàn phím.
   */
  function close() {
    panel.current?.hidePopover();
    trigger.current?.focus();
  }
  return <>
    <button ref={trigger} className="user-trigger" aria-label="Tài khoản" title={profile.userId ? 'Đổi người dùng' : 'Tài khoản'} popoverTarget="user-panel">
      <UserRound aria-hidden="true" />{profile.userId && <span className="user-label">Hồ sơ demo</span>}
    </button>
    <div ref={panel} id="user-panel" popover="auto" className="user-panel" role="dialog" aria-label="Tài khoản" onToggle={event => setOpen(event.currentTarget.matches(':popover-open'))}>
      <h2>{profile.userId ? 'Hồ sơ đang dùng' : 'Chào bạn'}</h2>
      {profile.loading ? <p role="status">Đang tải…</p> : profile.error ? <><p role="alert">Chưa tải được hồ sơ.</p><button onClick={profile.retry}>Thử lại</button></>
        : profile.enabled ? <>
          {profile.userId && <p className="demo-user">{profile.userId}</p>}
          <p className="muted">Hồ sơ demo từ dữ liệu Amazon, không phải tài khoản đăng nhập.</p>
          {open && <UserPicker onSelect={value => { profile.selectUser(value); close(); }} current={profile.userId} />}
          {profile.userId && <button className="logout-button" onClick={() => { profile.selectUser(''); close(); }}><LogOut aria-hidden="true" /> Đăng xuất</button>}
        </> : <p className="muted">Bạn đang khám phá với tư cách khách.</p>}
    </div>
  </>;
}

/**
 * Hiển thị danh sách user_id có tìm kiếm, cuộn và phân trang.
 * Đầu vào: current: ID đang chọn; onSelect(value): callback nhận ID được chọn.
 * Đầu ra: JSX bộ chọn; tải tối đa 50 người dùng mỗi trang.
 */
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
