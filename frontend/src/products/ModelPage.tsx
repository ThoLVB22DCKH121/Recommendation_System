import { useResource } from '../useResource';

interface Metrics {
  test_samples: number; candidate_items: number;
  runs: { model: string; seed: number | null; 'Recall@1': number; 'Recall@10': number;
    'NDCG@10': number; 'Recall@20': number; 'NDCG@20': number }[];
  summary: { Recall1_mean: number; Recall10_mean: number; NDCG10_mean: number;
    Recall20_mean: number; NDCG20_mean: number };
}

const number = (value: number, digits = 0) => value.toLocaleString('vi-VN', {
  minimumFractionDigits: digits, maximumFractionDigits: digits,
});

export function ModelPage() {
  const { data, error, retry } = useResource<Metrics>('/api/recommendations/gru-metrics');
  return <div className="model-page">
    <header className="intro"><h1>Mô hình và thực nghiệm</h1>
      <p>GRU4Rec-style dự đoán sản phẩm tương tác tiếp theo từ chuỗi lịch sử theo thời gian.</p></header>
    <section className="model-explanation"><h2>Từ hồ sơ demo đến gợi ý</h2>
      <p>Chọn một hồ sơ qua biểu tượng tài khoản và đổi mô hình ở trang chủ. GRU đọc tối đa 50 tương tác
        gần nhất đã quan sát trong tập train; LightGCN dùng vector của người dùng đã học.</p>
      <p>Web ghép kết quả bằng mã sản phẩm Amazon. Các lượt tương tác validation/test không được dùng làm lịch sử phục vụ web.</p>
    </section>
    {error ? <div className="status-panel" role="alert"><p>Chưa tải được kết quả thực nghiệm GRU.</p>
      <button onClick={retry}>Thử lại kết quả</button></div>
      : !data ? <p role="status">Đang tải kết quả thực nghiệm…</p>
      : <>
        <section className="section-heading"><h2>Kết quả GRU trên tập test</h2>
          <p>{number(data.test_samples)} mẫu · {number(data.candidate_items)} sản phẩm · Full ranking.</p>
          <p>Trung bình ba seed 42, 7 và 2026; checkpoint đã được chọn bằng validation.</p>
        </section>
        <div className="evaluation-cards">
          {([
            ['Recall@1', data.summary.Recall1_mean, true],
            ['Recall@10', data.summary.Recall10_mean, true],
            ['NDCG@10', data.summary.NDCG10_mean, false],
            ['Recall@20', data.summary.Recall20_mean, true],
            ['NDCG@20', data.summary.NDCG20_mean, false],
          ] as const).map(([label, value, percent]) => <div key={label}><span>{label}</span>
            <strong>{number(value * (percent ? 100 : 1), percent ? 4 : 6)}{percent ? '%' : ''}</strong></div>)}
        </div>
        <div className="evaluation-table"><table><caption>Kết quả từng seed và baseline cố định</caption>
          <thead><tr><th>Mô hình</th><th>Seed</th><th>Recall@1 (%)</th><th>Recall@10 (%)</th><th>NDCG@10</th><th>Recall@20 (%)</th><th>NDCG@20</th></tr></thead>
          <tbody>{data.runs.map(row => <tr key={`${row.model}-${row.seed}`}><td>{row.model}</td><td>{row.seed ?? '—'}</td>
            <td>{number(row['Recall@1'] * 100, 4)}</td><td>{number(row['Recall@10'] * 100, 4)}</td>
            <td>{number(row['NDCG@10'], 6)}</td><td>{number(row['Recall@20'] * 100, 4)}</td><td>{number(row['NDCG@20'], 6)}</td></tr>)}</tbody>
        </table></div>
        <section className="model-explanation"><h2>Hiểu các chỉ số</h2>
          <p><strong>Recall@20:</strong> tỷ lệ mẫu có target trong 20 vị trí đầu. Mỗi mẫu có một target nên tương đương Hit Rate@20.</p>
          <p><strong>NDCG@20:</strong> target ở hạng r ≤ 20 đóng góp 1/log₂(r + 1), ngoài Top 20 đóng góp 0; lấy trung bình trên toàn bộ mẫu test.</p>
          <p>Số liệu được kiểm lại từ thứ hạng đã lưu, không huấn luyện lại và không thay checkpoint.
            Baseline trong bảng dùng tần suất train; danh sách khám phá cho khách trên web dùng số lượt đánh giá trong metadata.</p>
        </section>
      </>}
    <section className="model-explanation"><h2>Phân biệt hai chế độ phục vụ</h2>
      <p>LightGCN loại sản phẩm đã tương tác trong train. GRU giữ chúng trong tập ứng viên để đúng với thí nghiệm GRU đã chốt.
        Cần thống nhất cách chia dữ liệu, lọc ứng viên và các lần chạy trước khi kết luận mô hình nào tốt hơn.</p>
      <p>Gợi ý là các phương án cho cùng một bước tiếp theo; điểm mô hình không phải xác suất mua hàng.</p>
    </section>
  </div>;
}
