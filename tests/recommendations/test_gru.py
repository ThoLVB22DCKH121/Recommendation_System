import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import torch

from backend.app.recommendations.gru import GRU4Rec, SequenceGRU


def bundle(directory, histories=None):
    torch.manual_seed(42)
    model = SequenceGRU(n_items=4, embedding_dim=2, hidden_dim=3, dropout=.3)
    torch.save({'model_config': {'n_items': 4, 'embedding_dim': 2, 'hidden_dim': 3, 'dropout': .3},
                'model_state': model.state_dict()}, directory/'best_model.pt')
    (directory/'item_mapping.json').write_text(json.dumps({'C': 3, 'A': 1, 'D': 4, 'B': 2}))
    pq.write_table(pa.table({'user_id': ['known', 'other'],
                            'history_ids': histories or [[1, 2], [3]]}), directory/'train_histories.parquet')
    config = {'model_name': 'GRU4Rec-style', 'n_items': 4, 'n_users': 2, 'max_history': 50,
              'history_source': 'train_only', 'exclude_seen': False, 'files': {}}
    for name in ('best_model.pt', 'item_mapping.json', 'train_histories.parquet'):
        config['files'][name] = hashlib.sha256((directory/name).read_bytes()).hexdigest()
    (directory/'config.json').write_text(json.dumps(config))
    (directory/'test_interactions.parquet').write_text('must not read')
    (directory/'val_interactions.parquet').write_text('must not read')


class GRUTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        bundle(self.directory)

    def test_maps_ids_with_padding_offset_keeps_seen_and_ignores_held_out_files(self):
        model = GRU4Rec(self.directory)
        result = model.rank('known')
        self.assertEqual(set(result), {'A', 'B', 'C', 'D'})
        self.assertIsNone(model.rank('new'))
        self.assertEqual(model.histories['known'], [1, 2])
        self.assertEqual(result, model.rank('known'))

    def test_corrupt_or_wrongly_paired_artifacts_are_rejected(self):
        (self.directory/'item_mapping.json').write_text(json.dumps({'A': 0, 'B': 1}))
        with self.assertRaises(ValueError):
            GRU4Rec(self.directory)

    def test_invalid_history_id_and_empty_history_are_rejected(self):
        for invalid in ([[0], [2]], [[], [3]]):
            bundle(self.directory, invalid)
            with self.assertRaises(ValueError):
                GRU4Rec(self.directory)

    def test_train_only_provenance_required(self):
        path = self.directory/'config.json'
        config = json.loads(path.read_text())
        config['history_source'] = 'test'
        path.write_text(json.dumps(config))
        with self.assertRaises(ValueError):
            GRU4Rec(self.directory)


class FrozenNotebookParityTests(unittest.TestCase):
    def test_real_export_matches_the_three_notebook05_examples(self):
        root = Path(__file__).resolve().parents[2]
        directory = root/'ml/artifacts/gru4rec'
        model = GRU4Rec(directory)
        cases = json.loads((root/'tests/recommendations/fixtures/notebook05_predictions.json').read_text())
        for case in cases:
            ids = [model.item_indices[asin] for asin in case['history']]
            self.assertEqual(model.rank_items(ids)[:10], case['expected_asins'])
