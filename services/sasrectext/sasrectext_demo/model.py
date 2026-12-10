"""Kiến trúc và nạp checkpoint SASRecText–BLaIR phục vụ suy luận web.

Trích nguyên định nghĩa mô hình và Recommender từ pipeline đã kiểm chứng.
Nguồn và giấy phép: THIRD_PARTY_NOTICES.txt ở thư mục dịch vụ.
"""

import hashlib
import math
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F

PIPELINE_VERSION = 'sasrectext-lastout-full-v1'
MODEL_DEFAULTS = dict(max_len=50, text_dim=768, hidden_size=64, inner_size=256,
                      n_layers=2, n_heads=2, hidden_dropout=0.5,
                      attention_dropout=0.5, adaptor_dropout=0.2,
                      adaptor_hidden=300, layer_norm_eps=1e-12, use_sdpa=True)


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


class AdaptorLayer(nn.Module):
    def __init__(self, layers, dropout):
        super().__init__()
        modules = []
        for i, (left, right) in enumerate(zip(layers[:-1], layers[1:])):
            if i:
                modules.append(nn.ReLU())
            modules.extend([nn.Dropout(dropout), nn.Linear(left, right)])
        self.mlp_layers = nn.Sequential(*modules)

    def forward(self, value):
        return self.mlp_layers(value)


class MultiHeadAttention(nn.Module):
    def __init__(self, cfg):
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
        batch, length, width = x.shape
        def heads(value):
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
        super().__init__()
        self.dense_1 = nn.Linear(cfg['hidden_size'], cfg['inner_size'])
        self.dense_2 = nn.Linear(cfg['inner_size'], cfg['hidden_size'])
        self.LayerNorm = nn.LayerNorm(cfg['hidden_size'], eps=cfg['layer_norm_eps'])
        self.dropout = nn.Dropout(cfg['hidden_dropout'])

    def forward(self, x):
        value = self.dense_1(x)
        # Same erf GELU as RecBole 1.2.1; no extra dropout inside this FFN.
        value = value * 0.5 * (1.0 + torch.erf(value / math.sqrt(2.0)))
        return self.LayerNorm(x + self.dropout(self.dense_2(value)))


class TransformerLayer(nn.Module):
    def __init__(self, cfg):
        super().__init__()
        self.multi_head_attention = MultiHeadAttention(cfg)
        self.feed_forward = FeedForward(cfg)

    def forward(self, x, mask):
        return self.feed_forward(self.multi_head_attention(x, mask))


class TransformerEncoder(nn.Module):
    def __init__(self, cfg):
        super().__init__()
        self.layer = nn.ModuleList([TransformerLayer(cfg) for _ in range(cfg['n_layers'])])

    def forward(self, x, mask):
        for layer in self.layer:
            x = layer(x, mask)
        return x


class SASRecText(nn.Module):
    def __init__(self, cfg, features):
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
        if isinstance(module, (nn.Linear, nn.Embedding)):
            nn.init.normal_(module.weight, mean=0.0, std=0.02)
            if isinstance(module, nn.Linear) and module.bias is not None:
                nn.init.zeros_(module.bias)
        elif isinstance(module, nn.LayerNorm):
            nn.init.ones_(module.weight)
            nn.init.zeros_(module.bias)

    def encode_history(self, seq, lengths):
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
        return self.adaptor(self.plm_embedding.weight)

    def forward(self, seq, lengths, candidates=None):
        context = self.encode_history(seq, lengths)
        candidates = self.candidate_vectors() if candidates is None else candidates
        return context @ candidates.T


class Recommender:
    """A standalone best.pt contains both frozen features and display metadata."""
    def __init__(self, checkpoint_path, device=None):
        self.device = torch.device(device or ('cuda' if torch.cuda.is_available() else 'cpu'))
        self.bundle = torch.load(checkpoint_path, map_location='cpu', weights_only=True)
        bundle = self.bundle
        if bundle.get('format_version') != 1 or bundle.get('pipeline_version') != PIPELINE_VERSION:
            raise ValueError('Checkpoint không thuộc notebook này.')
        self.tokens = bundle['item_tokens']
        self.catalog = bundle['catalog']
        if len(self.tokens) != len(set(self.tokens)) or self.tokens[0] != '[PAD]' or len(self.tokens) != len(self.catalog):
            raise ValueError('Danh mục checkpoint không hợp lệ.')
        if any(token != entry['parent_asin'] for token, entry in zip(self.tokens, self.catalog)):
            raise ValueError('Metadata hiển thị không khớp ánh xạ sản phẩm.')
        self.item2id = {token: i for i, token in enumerate(self.tokens)}
        weight = bundle['state_dict']['plm_embedding.weight']
        if len(weight) != len(self.tokens):
            raise ValueError('Checkpoint thiếu vector cho danh mục.')
        self.model = SASRecText(bundle['model_config'], weight)
        self.model.load_state_dict(bundle['state_dict'], strict=True)
        self.model.to(self.device).eval()
        with torch.inference_mode():
            self.candidates = self.model.candidate_vectors()

    @torch.inference_mode()
    def recommend(self, history, k=10, exclude_history=None):
        if not isinstance(k, int) or not 1 <= k <= 20:
            raise ValueError('K phải là số nguyên trong khoảng 1 đến 20.')
        if not history:
            raise ValueError('Nhập ít nhất một mã sản phẩm trong danh mục.')
        unknown = [item for item in history if item not in self.item2id or item == '[PAD]']
        if unknown:
            raise ValueError(f'Mã ngoài danh mục: {unknown[:10]}. Dùng search_catalog để tra mã hợp lệ.')
        history = history[-self.model.cfg['max_len']:]
        seq = torch.tensor([[self.item2id[item] for item in history]], device=self.device)
        length = torch.tensor([len(history)], device=self.device)
        scores = self.model(seq, length, self.candidates)[0].float()
        scores[0] = -torch.inf
        if exclude_history is None:
            exclude_history = self.bundle['training_config']['exclude_history']
        if exclude_history:
            scores[seq[0]] = -torch.inf
        available = int(torch.isfinite(scores).sum())
        order = torch.argsort(scores, descending=True, stable=True)[:min(k, available)]
        return [dict(self.catalog[int(item)], rank=rank, score=float(scores[item])) for rank, item in enumerate(order, 1)]

    def search_catalog(self, text, limit=10):
        query = text.casefold()
        return [entry for entry in self.catalog[1:] if query in entry['title'].casefold() or query in entry['parent_asin'].casefold()][:limit]
