"""Suy luận GRU4Rec-style theo ml/notebook/Video_Games_FULL_04.ipynb."""

import json

import pyarrow.parquet as pq
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence


class GRU4RecVideoGames(nn.Module):
    """GRU4Rec-style architecture, CE loss; not original session-parallel code."""
    def __init__(self, n_items, embedding_dim=64, hidden_dim=128, dropout=0.3):
        """Đầu vào: số item, chiều embedding/hidden và dropout; đầu ra: mạng GRU đúng cấu hình checkpoint."""
        super().__init__()
        self.item_vectors = nn.Embedding(n_items + 1, embedding_dim, padding_idx=0)
        self.input_dropout = nn.Dropout(dropout)
        self.sequence_gru = nn.GRU(embedding_dim, hidden_dim, num_layers=1,
                                   batch_first=True, bias=False)
        self.output_projection = nn.Linear(hidden_dim, embedding_dim)
        nn.init.xavier_normal_(self.item_vectors.weight)
        for name, parameter in self.sequence_gru.named_parameters():
            if 'weight' in name:
                nn.init.xavier_uniform_(parameter)
        with torch.no_grad():
            self.item_vectors.weight[0].zero_()

    def encode_history(self, sequences, lengths):
        """Đầu vào: sequences (B,L), lengths (B); đầu ra: vector lịch sử (B,embedding_dim) tại bước cuối hợp lệ."""
        embeddings = self.input_dropout(self.item_vectors(sequences))
        packed = pack_padded_sequence(embeddings, lengths.cpu(),
                                      batch_first=True, enforce_sorted=False)
        _, final_state = self.sequence_gru(packed)
        return self.output_projection(final_state[-1])

    def score_all(self, sequences, lengths):
        """Đầu vào: chuỗi item và độ dài; đầu ra: điểm (B,N), cột 0 ứng với item ID 1, không có PAD."""
        context = self.encode_history(sequences, lengths)
        # Class 0 of logits represents item_id 1. Padding is never a candidate.
        return context @ self.item_vectors.weight[1:].T


def load_histories(directory, max_history):
    """Đầu vào: thư mục train và độ dài tối đa; đầu ra: user_id → chuỗi cuối train, gồm target đã quan sát."""
    latest = {}
    columns = ['user_id', 'history_length_original', 'timestamp', 'history_ids', 'target_id']
    # Số tương tác trước target giữ thứ tự cả khi timestamp trùng hoặc history đã bị cắt còn 50.
    for batch in pq.ParquetFile(directory / 'train.parquet').iter_batches(columns=columns):
        for row in batch.to_pylist():
            user = row['user_id']
            position = (row['history_length_original'], row['timestamp'])
            if user not in latest or position > latest[user][0]:
                latest[user] = (position, (row['history_ids'] + [row['target_id']])[-max_history:])
    return {user: history for user, (_, history) in latest.items()}


class GRU4RecRecommender:
    def __init__(self, directory):
        """Đầu vào: thư mục checkpoint, mapping và train; đầu ra: mô hình CPU đã nạp và lịch sử từng user."""
        torch.set_num_threads(1)
        bundle = torch.load(directory / 'best_model.pt', map_location='cpu', weights_only=True)
        self.model = GRU4RecVideoGames(**bundle['model_config'])
        self.model.load_state_dict(bundle['model_state'], strict=True)
        self.model.eval()
        mapping = json.loads((directory / 'item_mapping.json').read_text(encoding='utf-8'))
        # Điểm cột 0 là item ID 1; không dùng chỉ số của LightGCN/SASRecText.
        self.parent_asins = sorted(mapping, key=mapping.get)
        config = json.loads((directory / 'data_config.json').read_text(encoding='utf-8'))
        self.histories = load_histories(directory, config['max_history'])

    @torch.inference_mode()
    def rank(self, user_id):
        """Đầu vào: user_id; đầu ra: toàn bộ parent_asin theo điểm giảm dần, None nếu không có hồ sơ."""
        history = self.histories.get(user_id)
        if history is None:
            return None
        sequences = torch.tensor([history], dtype=torch.long)
        lengths = torch.tensor([len(history)], dtype=torch.long)
        scores = self.model.score_all(sequences, lengths)[0]
        # Giữ history như notebook; khi bằng điểm, item ID nhỏ đứng trước.
        order = torch.argsort(scores, descending=True, stable=True)
        return [self.parent_asins[index] for index in order.tolist()]
