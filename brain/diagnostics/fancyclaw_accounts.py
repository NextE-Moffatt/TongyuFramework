"""Freeze read-only, redacted snapshots of all registered Tongyu accounts."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3

from tongyu_brain.accounts import AccountRegistry
from tongyu_brain.redaction import redact


QUERIES = {
    'interaction_input': ('interaction_inputs', 'SELECT request_id,session_id,message,created_at FROM interaction_inputs ORDER BY rowid'),
    'interaction_turn': ('turns', 'SELECT request_id,session_id,user_text,assistant_text,created_at FROM turns ORDER BY id'),
    'interaction_output': ('interaction_outputs', 'SELECT request_id,session_id,answer,finish_reason,created_at FROM interaction_outputs ORDER BY rowid'),
    'task': ('tasks', 'SELECT id,instruction,status,plan,result,error,created_at,updated_at FROM tasks ORDER BY created_at'),
    'employee_step': ('steps', 'SELECT task_id,id,agent_id,instruction,deps,status,result,error FROM steps ORDER BY task_id,rowid'),
    'trace': ('traces', 'SELECT id,timestamp,kind,status,session_id,request_id,task_id,agent_id,details FROM traces ORDER BY id'),
}


def export_accounts(accounts_root, output):
    registry = AccountRegistry(accounts_root)
    # Read the registry without creating it or invoking startup migrations.
    with closing(sqlite3.connect(registry.path.as_uri() + '?mode=ro', uri=True)) as c:
        c.row_factory = sqlite3.Row
        accounts = [dict(r) for r in c.execute(
            'SELECT id AS account_id,username,created_at FROM accounts ORDER BY username')]
    output = Path(output)
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    manifest = {'schema_version': 1, 'redacted_before_export': True, 'accounts': []}
    for account in accounts:
        aid = account['account_id']
        source = registry.db_path(aid)
        entry = {**account, 'snapshot_started_at': datetime.now(timezone.utc).isoformat(),
                 'source_exists': source.is_file(), 'record_types': {}, 'absent_tables': []}
        if source.is_file():
            path = output / (aid + '.jsonl')
            digest, counts = hashlib.sha256(), Counter()
            with closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)) as c:
                c.row_factory = sqlite3.Row
                c.execute('PRAGMA query_only=ON')
                c.execute('BEGIN')
                tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as f:
                    for kind, (table, sql) in QUERIES.items():
                        if table not in tables:
                            entry['absent_tables'].append(table)
                            continue
                        for row in c.execute(sql):
                            item = dict(row)
                            for key in ('plan', 'deps', 'details'):
                                if item.get(key) is not None:
                                    item[key] = json.loads(item[key])
                            record = redact({'schema_version': 1, 'account_id': aid, 'record_type': kind, 'data': item})
                            raw = (json.dumps(record, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n').encode()
                            f.write(raw)
                            digest.update(raw)
                            counts[kind] += 1
            entry.update(file=path.name, sha256=digest.hexdigest(), bytes=path.stat().st_size,
                         records=sum(counts.values()), record_types=dict(counts))
        entry['snapshot_finished_at'] = datetime.now(timezone.utc).isoformat()
        manifest['accounts'].append(entry)
    path = output / 'accounts-manifest.json'
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write('\n')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--accounts-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export_accounts(args.accounts_root, args.output), ensure_ascii=False))


if __name__ == '__main__':
    main()
