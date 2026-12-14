import { createContext, useContext, useState, type ReactNode } from 'react';

const ProfileContext = createContext<{
  userId: string; selectUser: (value: string) => void;
} | null>(null);

/**
 * Chia sẻ hồ sơ demo trong tab hiện tại.
 * Đầu vào: children: các phần tử con; đọc user_id từ sessionStorage.
 * Đầu ra: JSX Provider chứa userId và selectUser.
 */
export function DemoProfileProvider({ children }: { children: ReactNode }) {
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
  return <ProfileContext.Provider value={{ userId, selectUser }}>{children}</ProfileContext.Provider>;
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
