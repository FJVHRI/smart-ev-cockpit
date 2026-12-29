"""HTTP-independent input checks and shared helpers."""
from datetime import datetime


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def require(condition, message, status=400):
    if not condition:
        raise ApiError(message, status)


def text(value, name, maximum=40):
    require(isinstance(value, str) and value.strip(), f'请填写{name}')
    value = value.strip()
    require(value.isprintable() and len(value) <= maximum, f'{name}格式不正确或超过 {maximum} 字')
    return value


def number_id(value):
    require(type(value) is int and 0 < value < 2**63, '编号应为正整数')
    return value


def stamp(timestamp=None):
    instant = datetime.now() if timestamp is None else datetime.fromtimestamp(timestamp)
    return instant.strftime('%Y-%m-%d %H:%M:%S')


def find(db, table, key, description):
    # Table names are internal constants. IDs always use SQL parameters.
    row = db.execute(f'SELECT * FROM {table} WHERE id=?', (key,)).fetchone()
    require(row is not None, f'没有找到该{description}', 404)
    return row
