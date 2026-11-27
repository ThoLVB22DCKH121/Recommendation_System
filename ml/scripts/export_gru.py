"""Export the frozen GRU and TRAIN-only user histories for the shared website."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
from zipfile import ZipFile

import pandas as pd
import pyarrow.parquet as pq


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def export(project, destination):
    source = project/'Web/artifacts'
    original = json.loads((source/'manifest.json').read_text(encoding='utf-8'))
    data_zip = project/'Data/Video_Games_common_full_v2.zip'
    if sha(data_zip) != original['sources']['data_zip_sha256']:
        raise ValueError('Dataset differs from the frozen GRU experiment')
    # Only train is read for serving histories. Validation/test are never loaded here.
    with ZipFile(data_zip) as archive:
        train = pd.read_parquet(io.BytesIO(archive.read('video_games_common_full/train.parquet')),
                                columns=['user_id', 'timestamp', 'history_length_original',
                                         'history_ids', 'target_id'])
    latest = (train.sort_values(['user_id', 'timestamp', 'history_length_original'], kind='stable')
              .groupby('user_id', sort=False).tail(1))
    histories = pd.DataFrame({
        'user_id': latest['user_id'].tolist(),
        # The last train target is already observed in train, so append it to the prefix.
        'history_ids': [(list(map(int, history)) + [int(target)])[-50:]
                        for history, target in zip(latest['history_ids'], latest['target_id'])],
    })
    mapping = json.loads((source/'item_mapping.json').read_text())
    light_dir = Path(__file__).resolve().parents[1]/'artifacts/lightgcn'
    light_items = pq.read_table(light_dir/'item_mapping.parquet', columns=['parent_asin']).to_pydict()
    light_users = pq.read_table(light_dir/'user_mapping.parquet', columns=['user_id']).to_pydict()
    if set(light_items['parent_asin']) != set(mapping) or set(light_users['user_id']) != set(histories['user_id']):
        raise ValueError('Group models do not share the same item/user cohort')
    if not histories['history_ids'].map(lambda sequence: 0 < len(sequence) <= 50
                                       and all(1 <= item <= len(mapping) for item in sequence)).all():
        raise ValueError('Invalid exported history')
    destination.mkdir(parents=True, exist_ok=True)
    for name in ('best_model.pt', 'item_mapping.json'):
        if sha(source/name) != original['files'][name]:
            raise ValueError(f'Frozen artifact changed: {name}')
        shutil.copy2(source/name, destination/name)
    histories.to_parquet(destination/'train_histories.parquet', index=False)
    for name in ('final_test_metrics.csv', 'final_test_summary.csv'):
        shutil.copy2(project/'Web/reports'/name, destination/name)
    config = {
        'model_name': 'GRU4Rec-style', 'n_items': len(mapping), 'n_users': len(histories),
        'max_history': 50, 'history_source': 'train_only', 'exclude_seen': False,
        'seed': original['seed'], 'epoch': original['epoch'],
        'source_data_sha256': sha(data_zip),
        'history_rule': 'last train prefix plus last train target; keep most recent 50; no held-out interactions',
        'files': {name: sha(destination/name) for name in (
            'best_model.pt', 'item_mapping.json', 'train_histories.parquet',
            'final_test_metrics.csv', 'final_test_summary.csv')},
    }
    (destination/'config.json').write_text(json.dumps(config, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({key: config[key] for key in ('model_name', 'n_items', 'n_users', 'seed', 'epoch',
                                                 'history_source', 'exclude_seen')}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1]/'artifacts/gru4rec')
    args = parser.parse_args()
    export(args.project_root.resolve(), args.output.resolve())
