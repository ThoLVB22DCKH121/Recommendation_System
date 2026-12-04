export class ApiError extends Error {
  /**
   * Tạo lỗi API có thông báo hiển thị cho người dùng.
   * Đầu vào: status: mã trạng thái HTTP.
   * Đầu ra: ApiError giữ status và message; HTTP 404 có thông báo riêng.
   */
  constructor(public status: number) {
    super(status === 404 ? 'Không tìm thấy sản phẩm này.' : 'Chưa thể tải dữ liệu. Vui lòng thử lại.');
  }
}

/**
 * Gọi API JSON có hỗ trợ hủy request.
 * Đầu vào: path: đường dẫn API; signal: AbortSignal để hủy.
 * Đầu ra: Promise<T> dữ liệu JSON; ném ApiError nếu HTTP không thành công, truyền lỗi mạng/hủy/JSON ra ngoài.
 */
export async function getJson<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(path, { signal, headers: { Accept: 'application/json' } });
  if (!response.ok) throw new ApiError(response.status);
  return response.json();
}
