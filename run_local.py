"""Run the shared demo with its own localhost-only PostgreSQL Docker container."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import secrets
from threading import Thread
from time import monotonic, sleep
from urllib.request import urlopen
import webbrowser

import psycopg
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT/'.runtime'


def private_database():
    """Keep demo data in a dedicated named volume; never change another database."""
    docker = shutil.which('docker')
    if not docker:
        raise RuntimeError('Cần mở Docker Desktop trước khi chạy web nhóm.')
    if subprocess.run([docker, 'info'], capture_output=True).returncode:
        raise RuntimeError('Docker chưa sẵn sàng. Mở Docker Desktop rồi chạy lại.')
    RUNTIME.mkdir(exist_ok=True)
    password_file = RUNTIME/'postgres_password.txt'
    if not password_file.exists():
        password_file.write_text(secrets.token_urlsafe(32))
    password_file.chmod(0o600)
    password = password_file.read_text().strip()
    env_file = RUNTIME/'postgres.env'
    env_file.write_text(f'POSTGRES_USER=gameshelf\nPOSTGRES_DB=gameshelf\nPOSTGRES_PASSWORD={password}\n')
    env_file.chmod(0o600)
    project_id = hashlib.sha256(str(ROOT).encode()).hexdigest()[:10]
    name = 'gameshelf-gru-' + project_id
    inspected = subprocess.run([docker, 'inspect', name], capture_output=True, text=True)
    if inspected.returncode:
        print('Đang chuẩn bị PostgreSQL 17 cho bản demo riêng…', flush=True)
        subprocess.run([docker, 'run', '-d', '--name', name, '--label', f'gameshelf.project={project_id}',
                        '--env-file', str(env_file), '-p', '127.0.0.1:55432:5432',
                        '-v', name+'-data:/var/lib/postgresql/data', 'postgres:17'], check=True,
                       stdout=subprocess.DEVNULL)
        started = True
    else:
        state = json.loads(inspected.stdout)[0]
        if state['Config'].get('Labels', {}).get('gameshelf.project') != project_id:
            raise RuntimeError('Tên container đã thuộc dự án khác; không thay đổi container đó.')
        started = not state['State']['Running']
        if started:
            subprocess.run([docker, 'start', name], check=True, stdout=subprocess.DEVNULL)
    settings = {'host': '127.0.0.1', 'port': 55432, 'user': 'gameshelf',
                'dbname': 'gameshelf', 'password': password}
    dsn = make_conninfo(**settings)
    deadline = monotonic() + 60
    while True:
        try:
            with psycopg.connect(dsn, connect_timeout=2):
                break
        except psycopg.Error:
            if monotonic() >= deadline:
                raise RuntimeError('PostgreSQL chưa sẵn sàng sau 60 giây.') from None
            sleep(.5)
    (RUNTIME/'local_database.json').write_text(json.dumps({
        'host': '127.0.0.1', 'port': 55432, 'user': 'gameshelf', 'dbname': 'gameshelf',
        'password_file': str(password_file), 'container': name}))
    return dsn, (docker, name, started)


def prepare_catalog(dsn):
    from backend.import_products import import_products
    metadata = ROOT/'ml/metadata/meta_Video_Games.jsonl.gz'
    mapping_path = ROOT/'ml/artifacts/gru4rec/item_mapping.json'
    if not metadata.exists():
        raise RuntimeError('Thiếu ml/metadata/meta_Video_Games.jsonl.gz; xem nguồn trong README.')
    allowed = set(json.loads(mapping_path.read_text()))
    receipt_path = RUNTIME/'catalog_import.json'
    with metadata.open('rb') as stream:
        signature = hashlib.file_digest(stream, 'sha256').hexdigest()
    receipt = json.loads(receipt_path.read_text()) if receipt_path.exists() else {}
    with psycopg.connect(dsn) as connection:
        connection.execute((ROOT/'backend/schema.sql').read_text())
        rows = connection.execute('SELECT COUNT(*) FROM products').fetchone()[0]
        if rows and receipt.get('metadata_sha256') == signature:
            return rows
        print('Đang nhập metadata thật vào cơ sở dữ liệu demo riêng…', flush=True)
        stats = import_products(metadata, connection, allowed_asins=allowed, skip_invalid=True)
        rows = connection.execute('SELECT COUNT(*) FROM products').fetchone()[0]
    receipt_path.write_text(json.dumps({'metadata_sha256': signature, 'catalog_rows': rows,
                                       'candidate_items': len(allowed), 'stats': dict(stats)}, indent=2))
    print(f'Đã nhập {rows:,} sản phẩm có metadata. Model vẫn xét {len(allowed):,} ứng viên.', flush=True)
    return rows


def open_when_ready(url):
    deadline = monotonic() + 60
    while monotonic() < deadline:
        try:
            with urlopen(url+'/api/recommendations/models', timeout=1) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            sleep(.5)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8001)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    os.chdir(ROOT)
    dsn, pg = private_database()
    try:
        prepare_catalog(dsn)
        os.environ['DATABASE_URL'] = dsn
        os.environ['RECOMMENDATION_DEMO_ENABLED'] = 'true'
        if not args.prepare_only:
            import uvicorn
            url = f'http://127.0.0.1:{args.port}'
            print(f'GameShelf: {url}', flush=True)
            if not args.no_browser:
                Thread(target=open_when_ready, args=(url,), daemon=True).start()
            uvicorn.run('backend.app.main:app', host='127.0.0.1', port=args.port)
    finally:
        # Stop only this launcher's own container, retaining its data volume for next time.
        if pg[2] and not args.prepare_only:
            subprocess.run([pg[0], 'stop', pg[1]], check=False,
                           stdout=subprocess.DEVNULL)
