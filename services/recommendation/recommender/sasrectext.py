"""SASRecText + BLaIR: giữ nguyên kiến trúc notebook, chỉ phục vụ suy luận.

Nguồn: ml/notebook/01_Train_SASRecText_BLaIR_full_last_out_K10_K20.ipynb.
Giấy phép mã tham khảo: ../LICENSE-SASRecText.
"""
import json
import math

import torch
from torch import nn
from torch.nn import functional as F


class AdaptorLayer(nn.Module):
    def __init__(self, layers, dropout):
        """Tạo adaptor; đầu vào: các chiều và dropout; đầu ra: MLP biến đổi vector văn bản."""
        super().__init__()
        modules = []
        for i, (left, right) in enumerate(zip(layers[:-1], layers[1:])):
            if i:
                modules.append(nn.ReLU())
            modules.extend([nn.Dropout(dropout), nn.Linear(left, right)])
        self.mlp_layers = nn.Sequential(*modules)

    def forward(self, value):
        """Đầu vào: vector (..., text_dim); đầu ra: vector (..., hidden_size) qua adaptor."""
        return self.mlp_layers(value)


class MultiHeadAttention(nn.Module):
    def __init__(self, cfg):
        """Đầu vào: cấu hình checkpoint; đầu ra: attention nhiều head với residual và post-norm."""
        super().__init__()
        width = cfg['hidden_size']
        self.n_heads = cfg['n_heads']
        if width % self.n_heads:
            raise ValueError('hidden_size phải chia hết cho n_heads.')
        self.head_width = width // self.n_heads
        self.query, self.key, self.value = (nn.Linear(width, width) for _ in range(3))
        self.dense = nn.Linear(width, width)
        self.LayerNorm = nn.LayerNorm(width, eps=cfg['layer_norm_eps'])
        self.out_dropout = nn.Dropout(cfg['hidden_dropout'])
        self.attn_dropout = nn.Dropout(cfg['attention_dropout'])
        self.use_sdpa = cfg.get('use_sdpa', True)

    def forward(self, x, additive_mask):
        """Đầu vào: x (B,L,H), mask nhân quả; đầu ra: biểu diễn (B,L,H) sau attention."""
        batch, length, width = x.shape
        def heads(value):
            """Đầu vào: tensor (B,L,H); đầu ra: (B,heads,L,H/heads) để tính attention."""
            return value.reshape(batch, length, self.n_heads, self.head_width).transpose(1, 2)
        q, k, v = (heads(layer(x)) for layer in [self.query, self.key, self.value])
        if self.use_sdpa:
            context = F.scaled_dot_product_attention(q, k, v, attn_mask=additive_mask.to(q.dtype),
                        dropout_p=self.attn_dropout.p if self.training else 0.0)
        else:
            scores = q @ k.transpose(-1, -2) / math.sqrt(self.head_width)
            probabilities = torch.softmax(scores + additive_mask.to(scores.dtype), dim=-1)
            context = self.attn_dropout(probabilities) @ v
        context = context.transpose(1, 2).contiguous().reshape(batch, length, width)
        return self.LayerNorm(x + self.out_dropout(self.dense(context)))


class FeedForward(nn.Module):
    def __init__(self, cfg):
        """Đầu vào: cấu hình checkpoint; đầu ra: FFN dùng GELU và post-norm như notebook."""
        super().__init__()
        self.dense_1 = nn.Linear(cfg['hidden_size'], cfg['inner_size'])
        self.dense_2 = nn.Linear(cfg['inner_size'], cfg['hidden_size'])
        self.LayerNorm = nn.LayerNorm(cfg['hidden_size'], eps=cfg['layer_norm_eps'])
        self.dropout = nn.Dropout(cfg['hidden_dropout'])

    def forward(self, x):
        """Đầu vào: tensor (B,L,H); đầu ra: tensor cùng chiều sau FFN và residual."""
        value = self.dense_1(x)
        # Same erf GELU as RecBole 1.2.1; no extra dropout inside this FFN.
        value = value * 0.5 * (1.0 + torch.erf(value / math.sqrt(2.0)))
        return self.LayerNorm(x + self.dropout(self.dense_2(value)))


class TransformerLayer(nn.Module):
    def __init__(self, cfg):
        """Đầu vào: cấu hình checkpoint; đầu ra: một lớp attention và FFN."""
        super().__init__()
        self.multi_head_attention = MultiHeadAttention(cfg)
        self.feed_forward = FeedForward(cfg)

    def forward(self, x, mask):
        """Đầu vào: chuỗi và mask; đầu ra: biểu diễn sau một lớp Transformer."""
        return self.feed_forward(self.multi_head_attention(x, mask))


class TransformerEncoder(nn.Module):
    def __init__(self, cfg):
        """Đầu vào: cấu hình checkpoint; đầu ra: chồng n_layers lớp Transformer."""
        super().__init__()
        self.layer = nn.ModuleList([TransformerLayer(cfg) for _ in range(cfg['n_layers'])])

    def forward(self, x, mask):
        """Đầu vào: chuỗi và mask; đầu ra: biểu diễn chuỗi sau toàn bộ encoder."""
        for layer in self.layer:
            x = layer(x, mask)
        return x


class SASRecText(nn.Module):
    def __init__(self, cfg, features):
        """Đầu vào: cfg và bảng BLaIR (N+1,768); đầu ra: mạng SASRecText với vector văn bản đóng băng."""
        super().__init__()
        self.cfg = dict(cfg)
        self.position_embedding = nn.Embedding(cfg['max_len'], cfg['hidden_size'])
        self.trm_encoder = TransformerEncoder(cfg)
        self.LayerNorm = nn.LayerNorm(cfg['hidden_size'], eps=cfg['layer_norm_eps'])
        self.dropout = nn.Dropout(cfg['hidden_dropout'])
        self.adaptor = AdaptorLayer([cfg['text_dim'], cfg['adaptor_hidden'], cfg['hidden_size']], cfg['adaptor_dropout'])
        # Initialize only trainable layers BEFORE attaching the frozen BLaIR table.
        self.apply(self._initialize)
        weight = torch.as_tensor(features, dtype=torch.float32).clone()
        if weight.ndim != 2 or weight.shape[1] != cfg['text_dim'] or not torch.isfinite(weight).all():
            raise ValueError('Bảng vector BLaIR sai kích thước hoặc chứa NaN/Inf.')
        if torch.count_nonzero(weight[0]):
            raise ValueError('E[0] phải là vector PAD bằng 0.')
        self.plm_embedding = nn.Embedding.from_pretrained(weight, freeze=True, padding_idx=0)

    @staticmethod
    def _initialize(module):
        """Đầu vào: một module; đầu ra: None, khởi tạo tham số giống notebook trước khi nạp checkpoint."""
        if isinstance(module, (nn.Linear, nn.Embedding)):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if isinstance(module, nn.Linear) and module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.LayerNorm):
            nn.init.ones_(module.weight)
            nn.init.zeros_(module.bias)

    def encode_history(self, seq, lengths):
        """Đầu vào: seq (B,L), lengths (B); đầu ra: vector (B,H) tại tương tác cuối hợp lệ."""
        if seq.ndim != 2 or seq.size(1) > self.cfg['max_len'] or (lengths < 1).any() or (lengths > seq.size(1)).any():
            raise ValueError('Lịch sử rỗng hoặc độ dài không hợp lệ.')
        positions = torch.arange(seq.size(1), device=seq.device)[None, :]
        x = self.adaptor(self.plm_embedding(seq)) + self.position_embedding(positions)
        x = self.dropout(self.LayerNorm(x))
        length = seq.size(1)
        allowed = (seq != 0)[:, None, None, :] & torch.ones(length, length, dtype=torch.bool, device=seq.device).tril()[None, None, :, :]
        mask = torch.where(allowed, 0.0, -10000.0)
        x = self.trm_encoder(x, mask)
        return x[torch.arange(len(seq), device=seq.device), lengths - 1]

    def candidate_vectors(self):
        """Đầu vào: không có; đầu ra: bảng ứng viên (N+1,H) sau adaptor, gồm PAD."""
        return self.adaptor(self.plm_embedding.weight)

    def forward(self, seq, lengths, candidates=None):
        """Đầu vào: chuỗi, độ dài và bảng ứng viên tùy chọn; đầu ra: điểm (B,N+1) bằng tích vô hướng."""
        context = self.encode_history(seq, lengths)
        candidates = self.candidate_vectors() if candidates is None else candidates
        return context @ candidates.T

class SASRecTextRecommender:
    def __init__(self, directory):
        """Đầu vào: thư mục best.pt và histories.json; đầu ra: model CPU và vector ứng viên dùng chung."""
        # Một thread tính toán/request tránh các request đồng thời chiếm toàn bộ CPU.
        torch.set_num_threads(1)
        bundle = torch.load(directory / 'best.pt', map_location='cpu', weights_only=True)
        self.parent_asins = bundle['item_tokens']
        self.model = SASRecText(bundle['model_config'], bundle['state_dict']['plm_embedding.weight'])
        self.model.load_state_dict(bundle['state_dict'], strict=True)
        self.model.eval()
        self.exclude_history = bundle['training_config']['exclude_history']
        # histories dùng chỉ số của checkpoint SASRecText, không phải mapping LightGCN.
        self.histories = json.loads((directory / 'histories.json').read_text(encoding='utf-8'))['users']
        with torch.inference_mode():
            self.candidates = self.model.candidate_vectors()

    @torch.inference_mode()
    def rank(self, user_id):
        """Đầu vào: user_id; đầu ra: toàn bộ parent_asin theo điểm giảm dần, None nếu hồ sơ không có."""
        history = self.histories.get(user_id)
        if history is None:
            return None
        history = history[-self.model.cfg['max_len']:]
        seq = torch.tensor([history], dtype=torch.long)
        lengths = torch.tensor([len(history)], dtype=torch.long)
        scores = self.model(seq, lengths, self.candidates)[0].float()
        scores[0] = -torch.inf  # PAD không phải sản phẩm.
        if self.exclude_history:
            scores[seq[0]] = -torch.inf
        # Giữ chính sách checkpoint; không lọc thêm theo catalog, nhóm hoặc rating.
        order = torch.argsort(scores, descending=True, stable=True)
        order = order[torch.isfinite(scores[order])]
        return [self.parent_asins[index] for index in order.tolist()]
