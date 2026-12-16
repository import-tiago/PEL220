"""Credenciais persistentes e primeira demonstracao, executadas pelo Compose."""
import json
import os
import secrets
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode


def credenciais():
    directory = Path('/run/fes')
    directory.mkdir(parents=True, exist_ok=True)
    state = directory / 'credenciais.json'
    saved = json.loads(state.read_text()) if state.exists() else {}
    for key in ('FES_DB_PASSWORD', 'MYSQL_ROOT_PASSWORD'):
        supplied = os.getenv(key)
        if key in saved and supplied and saved[key] != supplied:
            raise RuntimeError('Credenciais fornecidas diferem do volume persistente; preserve as senhas do banco.')
        if key not in saved:
            saved[key] = supplied or secrets.token_hex(24)
    temporary = state.with_suffix('.tmp')
    temporary.write_text(json.dumps(saved))
    temporary.replace(state)
    for key, filename in (('FES_DB_PASSWORD', 'mysql-password'),
                          ('MYSQL_ROOT_PASSWORD', 'mysql-root-password')):
        (directory / filename).write_text(saved[key])
        (directory / filename).chmod(0o444)
    state.chmod(0o600)
    print('Credenciais locais prontas no volume persistente (valores omitidos).', flush=True)


if __name__ == '__main__':
    credenciais()
