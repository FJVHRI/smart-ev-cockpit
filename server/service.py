"""Maintenance orders with server-calculated prices, slots and idempotent retries."""
import hashlib
import json
import re
import sqlite3
from datetime import datetime
from uuid import uuid4

from .catalog import CITIES, PLANS, STATIONS
from .common import ApiError, find, number_id, require, stamp, text
from .signature import signature_png


def stations(city=None):
    if city is None:
        return STATIONS
    require(city in CITIES, '该城市暂无服务站')
    return [station for station in STATIONS if station['city'] == city]


def present(db, row, detail=True):
    car = find(db, 'vehicles', row['vehicleId'], '车辆')
    station = STATIONS[row['stationId'] - 1]
    result = dict(row, plate=car['plate'], model=car['model'], city=station['city'],
                  station=station['name'], plans=json.loads(row['plans']))
    for key in ('requestId', 'requestHash'):
        result.pop(key, None)
    if not detail:
        result.pop('signature', None)
    return result


def orders(db, vehicle_id):
    query, params = 'SELECT * FROM orders', ()
    if vehicle_id is not None:
        find(db, 'vehicles', vehicle_id, '车辆')
        query, params = query + ' WHERE vehicleId=?', (vehicle_id,)
    rows = db.execute(query + ' ORDER BY rowid DESC', params)
    return [present(db, row, detail=False) for row in rows]


def book(db, data):
    request_id, fingerprint = None, None
    if 'requestId' in data:
        request_id = text(data['requestId'], '请求编号', 100)
        body = json.dumps(data, sort_keys=True, separators=(',', ':'))
        fingerprint = hashlib.sha256(body.encode()).hexdigest()
        previous = db.execute('SELECT * FROM orders WHERE requestId=?', (request_id,)).fetchone()
        if previous:
            require(previous['requestHash'] == fingerprint, '请求编号已用于另一笔预约', 409)
            return present(db, previous)

    car = find(db, 'vehicles', number_id(data.get('vehicleId')), '车辆')
    kind = data.get('type')
    require(kind in ('常规保养', '车辆维修'), '请选择维保类型')
    city = text(data.get('city'), '城市')
    station = number_id(data.get('stationId'))
    require(any(s['id'] == station for s in stations(city)), '服务站与所选城市不匹配')
    phone = text(data.get('phone'), '联系电话')
    require(re.fullmatch(r'1[3-9][0-9]{9}', phone), '请输入有效的 11 位手机号码')
    name = text(data.get('contact'), '联系人姓名', 32)
    date, slot = text(data.get('date'), '预约日期'), text(data.get('time'), '预约时间')
    try:
        appointment = datetime.strptime(f'{date} {slot}', '%Y-%m-%d %H:%M')
    except ValueError as exc:
        raise ApiError('预约日期或时间格式不正确') from exc
    require(appointment.strftime('%Y-%m-%d %H:%M') == f'{date} {slot}', '预约日期或时间格式不正确')
    require(appointment > datetime.now(), '请选择未来的预约时间')
    require('08:00' <= slot <= '18:00', '请在服务站营业时间 08:00 至 18:00 内预约')

    choices, price, days, signature = [], 299, 1, ''
    if kind == '车辆维修':
        ids = data.get('planIds')
        require(isinstance(ids, list) and 1 <= len(ids) <= len(PLANS), '请选择维修方案')
        require(all(type(i) is int for i in ids), '维修方案编号无效')
        choices = [p for p in PLANS if p['id'] in ids]
        require(len(choices) == len(ids), '维修方案重复或不存在')
        price = sum(p['price'] for p in choices)
        days = max(p['days'] for p in choices)
        signature = signature_png(data.get('signature'))

    key = 'WB' + datetime.now().strftime('%Y%m%d') + uuid4().hex[:8].upper()
    status = '待支付' if kind == '车辆维修' else '已预约'
    try:
        db.execute("""INSERT INTO orders
            (id,vehicleId,type,stationId,date,time,contact,phone,plans,price,days,status,
             createdAt,signature,requestId,requestHash)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (key, car['id'], kind, station, date, slot, name, phone,
             json.dumps(choices, ensure_ascii=False), price, days, status, stamp(),
             signature, request_id, fingerprint))
    except sqlite3.IntegrityError as exc:
        raise ApiError('该车辆在此时段已有预约，请更换时间', 409) from exc
    return present(db, find(db, 'orders', key, '工单'))


def change_status(db, key, action):
    order = find(db, 'orders', key, '工单')
    if action == 'pay':
        require(order['type'] == '车辆维修' and order['status'] in ('待支付', '已预约'),
                '该工单无需支付或无法支付', 409)
        status = '已预约'
    else:
        require(order['status'] in ('已预约', '待支付', '已取消'), '该工单无法取消', 409)
        status = '已取消'
    db.execute('UPDATE orders SET status=? WHERE id=?', (status, key))
    return present(db, find(db, 'orders', key, '工单'))
