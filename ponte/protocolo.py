"""Protocolo JSON da STIMGRASP: limites, validacao e codificacao.

Regras copiadas do contrato do firmware (README do firmware, revisao 2.2) e de
`FesLimits`/`ProtocolCodec.validateChannelFields` do app. O repositorio da
STIMGRASP nao e importado nem alterado.
"""
import json

CHANNELS = 8
F_MIN, F_MAX = 1, 136              # Hz
W_MIN, W_MAX, W_STEP = 180, 49670, 10  # us, largura de cada fase
I_MAX = 461                        # 0,1 mA; acima disso a placa limita
R_MIN, R_MAX, R_STEP = 0, 9000, 100  # ms
T_MAX = 3_600_000                  # ms; 0 = continuo
SLOT_OVERHEAD_US = 6950
MAX_LINE_BYTES = 95

STATES = {0: 'IDLE', 1: 'STARTING', 2: 'RUNNING', 3: 'STOPPING', 4: 'FAULT'}
FAULTS = {0: 'nenhuma', 1: 'emergencia', 2: 'UART', 3: 'DAC', 4: 'temporizacao',
          6: 'foreground', 7: 'inicializacao', 8: 'roteamento', 9: 'botao'}
FIELDS = ('ch', 'f', 'w', 'i', 'r', 't')


def slot_us(w):
    return 2 * w + SLOT_OVERHEAD_US


def frame_us(f):
    return 1_000_000 // f


def validate(ch, f, w, i, r, t):
    """Mesmas faixas e passos de validateChannelFields. Retorna None ou o motivo."""
    values = dict(ch=ch, f=f, w=w, i=i, r=r, t=t)
    for name, value in values.items():
        if not isinstance(value, int) or isinstance(value, bool):
            return f'{name} deve ser inteiro'
    if not 1 <= ch <= CHANNELS:
        return f'canal {ch} fora de 1..{CHANNELS}'
    if not F_MIN <= f <= F_MAX:
        return f'f={f} Hz fora de {F_MIN}..{F_MAX}'
    if not W_MIN <= w <= W_MAX or w % W_STEP:
        return f'w={w} us fora de {W_MIN}..{W_MAX}, passo {W_STEP}'
    if slot_us(w) > frame_us(f):
        return f'slot {slot_us(w)} us excede o periodo {frame_us(f)} us'
    if i < 0:
        return 'i negativa'
    if not R_MIN <= r <= R_MAX or r % R_STEP:
        return f'r={r} ms fora de {R_MIN}..{R_MAX}, passo {R_STEP}'
    if not 0 <= t <= T_MAX:
        return f't={t} ms fora de 0..{T_MAX}'
    return None


def encode_channel(ch, f, w, i, r, t):
    reason = validate(ch, f, w, i, r, t)
    if reason:
        raise ValueError(reason)
    line = json.dumps(dict(ch=ch, f=f, w=w, i=i, r=r, t=t), separators=(',', ':'))
    if len(line.encode()) > MAX_LINE_BYTES:
        raise ValueError('linha excede 95 bytes')
    return line


STATUS_QUERY = '{"st":1}'
LIMITS_QUERY = '{"lim":1}'
STOP = '{"stop":1}'


def decode(line):
    """Classifica uma linha recebida. Mensagens assincronas retornam ('ignorada', None)."""
    text = line.strip()
    if not text.startswith('{'):
        return 'ignorada', None
    try:
        data = json.loads(text)
    except ValueError:
        return 'ignorada', None
    if not isinstance(data, dict):
        return 'ignorada', None
    if 'result' in data:
        return 'resultado', data
    if 'st' in data:
        return 'estado', data
    if 'fmax' in data:
        return 'limites', data
    if 'bat' in data and 'mv' in data:
        return 'bateria', data
    return 'ignorada', None


def channel_view(status, ch=1):
    """Resumo de um canal a partir da resposta de {"st":1}."""
    k = ch - 1
    mask = status.get('on') or 0
    bat = status.get('bat')
    return {
        'state': STATES.get(status.get('st'), 'UNKNOWN'),
        'fault': status.get('fault', 0),
        'battery': None if bat is None else round(bat / 100, 2),
        'active': bool(mask >> k & 1),
        'f': (status.get('f') or [0] * CHANNELS)[k],
        'w': (status.get('w') or [0] * CHANNELS)[k],
        'i': (status.get('i') or [0] * CHANNELS)[k],
    }
