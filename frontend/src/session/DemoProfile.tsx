import { createContext, useContext, useState, type ReactNode } from 'react';
import { useResource } from '../shared/useResource';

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
  const settings = useResource<{ enabled: boolean }>('/api/auth/settings');
  // Lưu lựa chọn trong tab hiện tại; server vẫn quyết định chế độ demo có được bật.
  const [userId, setUserId] = useState(() => {
    try { return sessionStorage.getItem('gameshelf-demo-user') || ''; } catch { return ''; }
  });
  /**
   * Chọn hoặc đổi hồ sơ trong phiên demo.
   * Đầu vào: value: user_id của hồ sơ được chọn; chuỗi rỗng để đăng xuất.
   * Đầu ra: void; cập nhật React state và sessionStorage nếu bộ nhớ khả dụng.
   */
  function selectUser(value: string) {
    setUserId(value);
    try {
      if (value) sessionStorage.setItem('gameshelf-demo-user', value);
      else sessionStorage.removeItem('gameshelf-demo-user');
    } catch { /* Vẫn đổi hồ sơ bằng state khi trình duyệt chặn sessionStorage. */ }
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
