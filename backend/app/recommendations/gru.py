"""GRU adapter: chronological train-only histories -> scores for the shared ASIN catalog."""

import hashlib
import json

import numpy as np
import pyarrow.parquet as pq
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence


class SequenceGRU(nn.Module):
    """Same parameter names and shapes as the frozen notebook-04 checkpoint."""
    def __init__(self, n_items, embedding_dim=64, hidden_dim=128, dropout=0.3):
        super().__init__()
        self.item_vectors = nn.Embedding(n_items + 1, embedding_dim, padding_idx=0)
        self.input_dropout = nn.Dropout(dropout)
        self.sequence_gru = nn.GRU(embedding_dim, hidden_dim, num_layers=1,
                                   batch_first=True, bias=False)
        self.output_projection = nn.Linear(hidden_dim, embedding_dim)

    def score_all(self, sequence, lengths):
        vectors = self.input_dropout(self.item_vectors(sequence))
        packed = pack_padded_sequence(vectors, lengths.cpu(), batch_first=True, enforce_sorted=False)
        _, hidden = self.sequence_gru(packed)
        context = self.output_projection(hidden[-1])
        return context @ self.item_vectors.weight[1:].T


class GRU4Rec:
    def __init__(self, directory):
        self.config = json.loads((directory/'config.json').read_text(encoding='utf-8'))
        if (self.config.get('model_name') != 'GRU4Rec-style'
                or self.config.get('history_source') != 'train_only'
                or self.config.get('exclude_seen') is not False):
            raise ValueError('Invalid GRU serving protocol')
        for name in ('best_model.pt', 'item_mapping.json', 'train_histories.parquet'):
            with (directory/name).open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            if digest != self.config['files'][name]:
                raise ValueError(f'GRU artifact mismatch: {name}')
        mapping = json.loads((directory/'item_mapping.json').read_text(encoding='utf-8'))
        n_items = self.config['n_items']
        if (len(mapping) != n_items or set(mapping.values()) != set(range(1, n_items + 1))
                or any(not isinstance(asin, str) or not asin for asin in mapping)):
            raise ValueError('GRU mapping must use IDs 1..N; padding 0 is not a product')
        self.item_indices = mapping
        self.item_ids = [''] * n_items
        for asin, item_id in mapping.items():
            self.item_ids[item_id - 1] = asin
        checkpoint = torch.load(directory/'best_model.pt', map_location='cpu', weights_only=True)
        if checkpoint['model_config']['n_items'] != n_items:
            raise ValueError('GRU checkpoint and mapping disagree')
        self.model = SequenceGRU(**checkpoint['model_config'])
        self.model.load_state_dict(checkpoint['model_state'], strict=True)
        if not all(torch.isfinite(parameter).all() for parameter in self.model.parameters()):
            raise ValueError('GRU checkpoint has non-finite parameters')
        self.model.eval()
        self.max_history = self.config['max_history']
        table = pq.read_table(directory/'train_histories.parquet', columns=['user_id', 'history_ids'])
        users, histories = table['user_id'].to_pylist(), table['history_ids'].to_pylist()
        if (len(users) != self.config['n_users'] or len(set(users)) != len(users)
                or any(not isinstance(user, str) or not user for user in users)):
            raise ValueError('Invalid train-history users')
        for history in histories:
            if (not isinstance(history, list) or not 0 < len(history) <= self.max_history
                    or any(type(item) is not int or not 1 <= item <= n_items for item in history)):
                raise ValueError('Invalid train-history item IDs')
        self.histories = dict(zip(users, histories))
        self.user_indices = {user: index for index, user in enumerate(users)}

    @torch.inference_mode()
    def rank_items(self, history_ids):
        """Return all candidate ASINs in descending score order; retain seen items."""
        recent = history_ids[-self.max_history:]
        if not recent or any(type(item) is not int or not 1 <= item <= len(self.item_ids) for item in recent):
            raise ValueError('History must contain known GRU item IDs')
        sequence = torch.tensor([recent], dtype=torch.long)
        scores = self.model.score_all(sequence, torch.tensor([len(recent)]))[0].numpy()
        if not np.isfinite(scores).all():
            raise ValueError('Non-finite GRU scores')
        # Original GRU tie policy: ascending 1-based item ID, not LightGCN's 0-based mapping.
        order = np.argsort(-scores, kind='stable')
        return [self.item_ids[index] for index in order]

    def rank(self, user_id):
        history = self.histories.get(user_id)
        return None if history is None else self.rank_items(history)
