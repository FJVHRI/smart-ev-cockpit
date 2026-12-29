"""Car commands and a lazy, restart-safe charging simulation."""
import math
import re
import sqlite3

from .common import ApiError, find, number_id, require, stamp, text

CAPACITY = 90  # kWh
MAX_RANGE = 600  # km
SIM_MINUTES_PER_SECOND = 2
PLATE = re.compile('[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼][A-Z][A-Z0-9]{5,6}')
SESSION_SQL = """SELECT s.*, c.name, c.power FROM charges s
                 JOIN chargers c ON c.id=s.chargerId"""


def log_event(db, vehicle_id, action, at):
    db.execute('INSERT INTO events(vehicleId,action,createdAt) VALUES (?,?,?)',
               (vehicle_id, action, stamp(at)))


def progress(session, now):
    """Calculate from immutable inputs to avoid drift caused by polling intervals."""
    minutes = max(0, now - session['started']) * SIM_MINUTES_PER_SECOND
    start, target, power = session['startBattery'], session['target'], session['power']
    required = (target - start) * CAPACITY / 100
    total = required / power * 60
    battery = target if minutes >= total else start + minutes * power / 60 * 100 / CAPACITY
    return battery, max(0, total - minutes), session['started'] + total / SIM_MINUTES_PER_SECOND


def finish(db, session, battery, ended, status):
    db.execute("UPDATE charges SET ended=?, endBattery=?, status=? WHERE id=?",
               (ended, battery, status, session['id']))
    db.execute('UPDATE vehicles SET battery=? WHERE id=?', (battery, session['vehicleId']))
    log_event(db, session['vehicleId'], '充电' + status, ended)


def settle_charges(db, now):
    """Complete expired sessions before reading a vehicle or reserving a charger."""
    for session in db.execute(SESSION_SQL + ' WHERE s.ended IS NULL').fetchall():
        battery, remaining, deadline = progress(session, now)
        if remaining == 0:
            finish(db, session, battery, deadline, '已充满' if battery == 100 else '已完成')


def active(db, vehicle_id):
    return db.execute(SESSION_SQL + ' WHERE s.vehicleId=? AND s.ended IS NULL',
                      (vehicle_id,)).fetchone()


def displayed_level(battery):
    # Show 100% only after the battery actually reached full capacity.
    return 100 if battery >= 100 else min(99.9, round(battery, 1))


def battery_display(battery):
    level = displayed_level(battery)
    return {'battery': level, 'range': round(level * MAX_RANGE / 100)}


def vehicle(db, car, now):
    session = active(db, car['id'])
    battery = progress(session, now)[0] if session else car['battery']
    result = dict(car, charging=bool(session), maxRange=MAX_RANGE, capacity=CAPACITY)
    result.update(battery_display(battery))
    for key in ('locked', 'windows', 'trunk'):
        result[key] = bool(result[key])
    return result


def add_vehicle(db, data, now):
    model = text(data.get('model'), '车型', 32)
    brand = text(data.get('brand', model.split()[0]), '品牌', 32)
    plate = text(data.get('plate'), '车牌号', 12).upper().replace('·', '').replace(' ', '')
    require(PLATE.fullmatch(plate), '请输入有效的车牌号码，例如津AD68888')
    try:
        key = db.execute('INSERT INTO vehicles(brand,model,plate) VALUES (?,?,?)',
                         (brand, model, plate)).lastrowid
    except sqlite3.IntegrityError as exc:
        raise ApiError('该车牌已添加', 409) from exc
    log_event(db, key, '已添加车辆', now)
    return vehicle(db, find(db, 'vehicles', key, '车辆'), now)


def control(db, car, command, data, now):
    actions = {'lock': ('locked', '已锁车', '已开锁'), 'windows': ('windows', '车窗已打开', '车窗已关闭'),
               'trunk': ('trunk', '后备厢已打开', '后备厢已关闭')}
    if command in actions:
        column, on, off = actions[command]
        value = data.get('locked' if command == 'lock' else 'open')
        require(type(value) is bool, '控制状态应为布尔值')
        if value == bool(car[column]):
            return vehicle(db, car, now)
        db.execute(f'UPDATE vehicles SET {column}=? WHERE id=?', (value, car['id']))
        action = on if value else off
    else:
        action = {'horn': '已闪灯鸣笛', 'lights': '已闪灯'}[command]
    log_event(db, car['id'], action, now)
    return vehicle(db, find(db, 'vehicles', car['id'], '车辆'), now)


def charger(db, row):
    busy = db.execute('SELECT 1 FROM charges WHERE chargerId=? AND ended IS NULL',
                      (row['id'],)).fetchone()
    return dict(row, busy=bool(busy))


def add_charger(db, data):
    name = text(data.get('name'), '充电桩名称', 32)
    location = text(data.get('location', '家庭车位'), '安装位置', 48)
    power = data.get('power', 7)
    require(type(power) in (int, float) and 1 <= power <= 180, '功率应在 1 至 180 kW 之间')
    try:
        key = db.execute('INSERT INTO chargers(name,power,location) VALUES (?,?,?)',
                         (name, power, location)).lastrowid
    except sqlite3.IntegrityError as exc:
        raise ApiError('该充电桩名称已存在', 409) from exc
    return charger(db, find(db, 'chargers', key, '充电桩'))


def charging(db, car, action, data, now):
    session = active(db, car['id'])
    if action == 'start':
        require(not session, '该车辆正在充电', 409)
        device = find(db, 'chargers', number_id(data.get('chargerId')), '充电桩')
        require(not charger(db, device)['busy'], '该充电桩正在使用中', 409)
        target = data.get('target', 100)
        require(car['battery'] < 100, '电池已充满', 409)
        require(type(target) in (int, float) and car['battery'] < target <= 100,
                '目标电量需高于当前电量且不超过 100%')
        db.execute("""INSERT INTO charges(vehicleId,chargerId,started,startBattery,target)
                      VALUES (?,?,?,?,?)""", (car['id'], device['id'], now, car['battery'], target))
        log_event(db, car['id'], '开始充电', now)
        session = active(db, car['id'])

    if not session:
        require(action != 'stop', '该车辆未在充电', 409)
        return dict(charging=False, chargerId=None, startedAt=None, power=0, energy=0,
                    remainingMinutes=0, elapsedMinutes=0, target=100, **battery_display(car['battery']))

    battery, remaining, _ = progress(session, now)
    running = action != 'stop'
    if not running:
        finish(db, session, battery, now, '已停止')
    return dict(charging=running, chargerId=session['chargerId'], startedAt=stamp(session['started']),
                power=session['power'] if running else 0, target=session['target'],
                energy=round((battery - session['startBattery']) * CAPACITY / 100, 2),
                remainingMinutes=math.ceil(remaining) if running else 0,
                elapsedMinutes=round(max(0, now - session['started']) * SIM_MINUTES_PER_SECOND, 1),
                **battery_display(battery))


def history(db, car):
    rows = db.execute(SESSION_SQL + """ WHERE s.vehicleId=? AND s.ended IS NOT NULL
                                      ORDER BY s.id DESC""", (car['id'],))
    return [dict(id=r['id'], chargerId=r['chargerId'], name=r['name'], status=r['status'],
                 startedAt=stamp(r['started']), endedAt=stamp(r['ended']),
                 startBattery=displayed_level(r['startBattery']), endBattery=displayed_level(r['endBattery']),
                 energy=round((r['endBattery'] - r['startBattery']) * CAPACITY / 100, 2),
                 elapsedMinutes=round(max(0, r['ended'] - r['started']) * SIM_MINUTES_PER_SECOND, 1))
            for r in rows]
