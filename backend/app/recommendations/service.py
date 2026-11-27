"""Load a matched artifact bundle once and rank unseen items by dot product."""

import json
from functools import lru_cache
from threading import Lock

import numpy as np
import pyarrow.parquet as pq

from backend.app.config import recommendation_artifacts, gru_artifacts
from backend.app.products.schemas import present_product


class ModelUnavailable(RuntimeError):
    """Artifacts are absent, corrupt or incompatible; never return fake scores."""


def _mapping(path, index_column, id_column, size):
    table = pq.read_table(path, columns=[index_column, id_column])
    indices = table[index_column].to_numpy()
    identifiers = table[id_column].to_pylist()
    if (indices.dtype.kind not in "iu" or len(indices) != size
            or not np.array_equal(np.sort(indices), np.arange(size))
            or any(not isinstance(value, str) or not value or "\0" in value for value in identifiers)
            or len(set(identifiers)) != size):
        raise ValueError(f"Invalid mapping: {path.name}")
    # Parquet row order is not an embedding index; always use the explicit index.
    return [identifiers[i] for i in np.argsort(indices)]


class LightGCN:
    def __init__(self, directory):
        """Read [users, dimensions], [items, dimensions] and train-only CSR history."""
        config = json.loads((directory / "config.json").read_text(encoding="utf-8"))
        if config.get("model_name") != "LightGCN":
            raise ValueError("Expected LightGCN artifacts")
        self.users = np.load(directory / "user_emb.npy", mmap_mode="r", allow_pickle=False)
        self.items = np.load(directory / "item_emb.npy", mmap_mode="r", allow_pickle=False)
        for matrix, count in ((self.users, config["n_users"]), (self.items, config["n_items"])):
            if (matrix.shape != (count, config["embedding_dim"]) or count <= 0
                    or config["embedding_dim"] <= 0 or matrix.dtype.kind != "f"
                    or not np.isfinite(matrix).all()):
                raise ValueError("Invalid embedding shape or values")
        users = _mapping(directory / "user_mapping.parquet", "user_idx", "user_id", len(self.users))
        self.user_indices = {user: i for i, user in enumerate(users)}
        self.item_ids = _mapping(directory / "item_mapping.parquet", "item_idx", "parent_asin", len(self.items))
        train = pq.read_table(directory / "train_interactions.parquet", columns=["user_idx", "item_idx"])
        u, i = train["user_idx"].to_numpy(), train["item_idx"].to_numpy()
        if (u.dtype.kind not in "iu" or i.dtype.kind not in "iu"
                or np.any(u < 0) or np.any(u >= len(self.users))
                or np.any(i < 0) or np.any(i >= len(self.items))):
            raise ValueError("Train interactions reference invalid indices")
        self.seen_items = i[np.argsort(u, kind="stable")]
        self.offsets = np.concatenate(([0], np.cumsum(np.bincount(u, minlength=len(self.users)))))

    def rank(self, user_id):
        """Return ranked ASINs, [] if exhausted, or None for an unknown user.

        Score = item embedding @ user embedding; no cosine normalization.
        Never load validation/test interactions or use them as exclusion history.
        """
        user = self.user_indices.get(user_id)
        if user is None:
            return None
        scores = self.items @ self.users[user]
        if not np.isfinite(scores).all():
            raise ModelUnavailable("Non-finite inference scores")
        scores[self.seen_items[self.offsets[user]:self.offsets[user + 1]]] = -np.inf
        # Sorting 25k items also provides deterministic ties and catalog backfill.
        order = np.argsort(-scores, kind="stable")
        return [self.item_ids[index] for index in order if np.isfinite(scores[index])]


_load_lock = Lock()


@lru_cache(maxsize=1)
def _load_model(directory):
    try:
        return LightGCN(directory)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ModelUnavailable("Invalid LightGCN bundle") from exc


def get_model():
    """Prevent concurrent first requests from loading duplicate model bundles."""
    with _load_lock:
        return _load_model(recommendation_artifacts())


@lru_cache(maxsize=1)
def _load_gru(directory):
    try:
        from backend.app.recommendations.gru import GRU4Rec
        return GRU4Rec(directory)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, ImportError) as exc:
        raise ModelUnavailable('Invalid GRU4Rec bundle') from exc


def get_gru_model():
    with _load_lock:
        return _load_gru(gru_artifacts())


def recommend(connection, user_id, limit, model='lightgcn'):
    """Return up to limit catalog cards in model order, with an explicit strategy."""
    if model not in ('lightgcn', 'gru4rec'):
        raise ValueError('Unknown recommendation model')
    adapter = (get_model() if model == 'lightgcn' else get_gru_model()) if user_id else None
    ranked = adapter.rank(user_id) if adapter is not None else None
    if ranked is None:
        rows = connection.execute(
            "SELECT * FROM products WHERE main_category = 'Video Games' "
            "ORDER BY rating_number DESC, parent_asin ASC LIMIT %s", (limit,),
        ).fetchall()
        strategy, reason = "popular", "unknown_user" if user_id else "guest"
    else:
        # Join before LIMIT so absent metadata never consumes a recommendation slot.
        rows = connection.execute(
            "SELECT p.* FROM unnest(%s::text[]) WITH ORDINALITY AS r(asin, position) "
            "JOIN products p ON p.parent_asin = r.asin ORDER BY r.position LIMIT %s",
            (ranked, limit),
        ).fetchall()
        strategy, reason = model, "known_user"
    return {"items": [present_product(row) for row in rows], "strategy": strategy, "reason": reason,
            'selected_model': model,
            'history_length': len(adapter.histories[user_id]) if strategy == 'gru4rec' else None,
            'seen_policy': ('keep_seen' if model == 'gru4rec' else 'exclude_train_seen')
                           if ranked is not None else 'not_applicable'}
