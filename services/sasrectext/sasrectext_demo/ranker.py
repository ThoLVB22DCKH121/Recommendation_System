"""Suy luận SASRecText–BLaIR bằng checkpoint portable và lịch sử train."""

import hashlib
import json
import math
from pathlib import Path
from threading import Lock

import torch

from .model import MODEL_DEFAULTS, Recommender, sha256_file


class SASRecTextUnavailable(RuntimeError):
    """Checkpoint hoặc kết quả suy luận không hợp lệ; không trả kết quả thay thế."""


class SASRecTextRanker:
    strategy = 'sasrectext'
    history_max_length = 50

    def __init__(self, directory, history_scope='train'):
        """Đầu vào: thư mục best.pt/histories.json. Đầu ra: nạp CPU, E (N+1,768), V (N+1,64); không train."""
        directory = Path(directory)
        checkpoint = directory / 'best.pt'
        self.recommender = Recommender(checkpoint, device='cpu')
        bundle = self.recommender.bundle
        config = bundle['training_config']
        if (config['learning_rate'] != 0.0001 or config['seed'] != 2024 or config['topk'] != [10, 20]
                or config['exclude_history'] is not False):
            raise ValueError('Expected full-text LR 0.0001, K=10/20, exclude_history=False')
        if any(bundle['model_config'].get(key) != value for key, value in MODEL_DEFAULTS.items()):
            raise ValueError('Checkpoint architecture differs from the recorded SASRecText configuration')
        manifest_path = directory / 'histories.json'
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        checkpoint_hash = sha256_file(checkpoint)
        if (not isinstance(manifest, dict) or manifest.get('format_version') != 1 or manifest.get('source_split') != 'train'
                or manifest.get('checkpoint_sha256') != checkpoint_hash):
            raise ValueError('Histories must match this checkpoint and the train split')
        if history_scope not in {'train', 'all_observed'}:
            raise ValueError('Unsupported serving history scope')
        self.context_source = history_scope
        self.history_source = 'train'
        self.full_histories = None
        self.histories = manifest['users']
        if not isinstance(self.histories, dict) or not self.histories:
            raise ValueError('No training histories available')
        count = len(self.recommender.tokens)
        for user, history in self.histories.items():
            if (not user or len(user) > 100 or any(c.isspace() or c == '\0' for c in user)
                    or not isinstance(history, list) or not 1 <= len(history) <= 50
                    or any(type(i) is not int or not 1 <= i < count for i in history)):
                raise ValueError('Invalid user or history item ID')
        observed_path = directory / 'observed_histories.json'
        observed_hash = 'absent'
        if observed_path.is_file():
            observed = json.loads(observed_path.read_text(encoding='utf-8'))
            if (not isinstance(observed, dict) or observed.get('format_version') != 1
                    or observed.get('scope') != 'all_observed'
                    or observed.get('checkpoint_sha256') != checkpoint_hash
                    or (manifest.get('source_sha256') and
                        observed.get('source_sha256', {}).get('train') != manifest['source_sha256'])):
                raise ValueError('Observed histories do not match the checkpoint and training source')
            histories = observed['users']
            if not isinstance(histories, dict) or set(histories) != set(self.histories):
                raise ValueError('Observed profiles do not match the training profiles')
            for user, history in histories.items():
                if (not isinstance(history, list) or not history
                        or any(not isinstance(item, str) or not item or item == '[PAD]' for item in history)):
                    raise ValueError('Invalid observed interaction history')
            self.full_histories = histories
            self.history_source = 'all_observed'
            self.history_max_length = None
            observed_hash = sha256_file(observed_path)
        if history_scope == 'all_observed':
            if self.full_histories is None:
                raise ValueError('Prepare observed_histories.json before serving all observed interactions')
            self.histories = {
                user: [self.recommender.item2id[item] for item in history
                       if item in self.recommender.item2id][-50:]
                for user, history in self.full_histories.items()
            }
            if any(not history for history in self.histories.values()):
                raise ValueError('A profile has no eligible model context')
        if not torch.isfinite(self.recommender.candidates).all():
            raise ValueError('Non-finite candidate vectors')
        self.user_indices = {user: i for i, user in enumerate(sorted(self.histories))}
        self.cache_version = hashlib.sha256(
            (f'sasrectext-rank-v2:{history_scope}:{checkpoint_hash}:'
             + sha256_file(manifest_path) + ':' + observed_hash).encode()
        ).hexdigest()
        self._lock = Lock()

    def history_parent_asins(self, user_id):
        """Đầu vào: user_id. Đầu ra: toàn bộ ASIN đã quan sát từ cũ đến mới; trả bản sao, không cắt theo cửa sổ mô hình."""
        if self.full_histories is not None:
            history = self.full_histories.get(user_id)
            return list(history) if history is not None else None
        return self.context_parent_asins(user_id)

    def context_parent_asins(self, user_id):
        """Đầu vào: user_id. Đầu ra: tối đa 50 ASIN hợp lệ thực sự được dùng suy luận; ID lạ trả None."""
        history = self.histories.get(user_id)
        if history is None:
            return None
        return [self.recommender.tokens[item_id] for item_id in history]

    @torch.inference_mode()
    def rank(self, user_id):
        """Đầu vào: user_id. Đầu ra: toàn danh mục theo điểm, hòa theo ID; loại PAD, giữ history; ID lạ trả None."""
        history = self.histories.get(user_id)
        if history is None:
            return None
        with self._lock:
            sequence = torch.tensor([history], dtype=torch.long)
            lengths = torch.tensor([len(history)], dtype=torch.long)
            scores = self.recommender.model(sequence, lengths, self.recommender.candidates)[0].float()
            if not torch.isfinite(scores).all():
                raise SASRecTextUnavailable('Non-finite inference scores')
            scores[0] = -torch.inf
            order = torch.argsort(scores, descending=True, stable=True).tolist()
        return [self.recommender.tokens[i] for i in order if i != 0]

    @torch.inference_mode()
    def recommend(self, user_id, k=10):
        """Đầu vào: user_id và K=10/20. Đầu ra: ASIN, hạng, điểm và metadata checkpoint; ID lạ trả None."""
        if type(k) is not int or k not in {10, 20}:
            raise ValueError('K must be 10 or 20')
        history = self.context_parent_asins(user_id)
        if history is None:
            return None
        with self._lock:
            rows = self.recommender.recommend(history, k=k, exclude_history=False)
        if len(rows) != min(k, len(self.recommender.tokens) - 1) or any(not math.isfinite(row['score']) for row in rows):
            raise SASRecTextUnavailable('Non-finite inference scores')
        return rows
