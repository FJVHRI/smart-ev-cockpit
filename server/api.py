"""JSON resource routing. Paths are relative to /api."""
import re
import time

from . import catalog, service, vehicles
from .common import ApiError, find, number_id, require, text


def parse_id(raw):
    require(re.fullmatch('[0-9]{1,19}', raw), '编号应为正整数')
    return number_id(int(raw))


def dispatch(db, method, path, params, data):
    get = method == 'GET'
    if path == '/health' and get:
        return {'status': 'ok'}

    if path.startswith('/weather/'):
        if path == '/weather/cities' and get:
            return list(catalog.CITIES)
        if path == '/weather/current' and not get:
            city = text(data.get('city'), '城市')
            result = catalog.weather(city)
            db.execute('UPDATE preferences SET city=? WHERE id=1', (city,))
            return result
        if get and path in ('/weather/current', '/weather/forecast'):
            city = db.execute('SELECT city FROM preferences WHERE id=1').fetchone()[0]
            if path == '/weather/forecast':
                return catalog.weather(params.get('city', city))['forecast']
            return catalog.weather(city)

    if path.startswith('/analytics/') and get:
        key = path[len('/analytics/'):]
        if key == 'summary':
            return catalog.summarize(**catalog.SAMPLES)
        if key in catalog.SAMPLES:
            return catalog.SAMPLES[key]

    if path.startswith('/service/'):
        if path == '/service/plans' and get:
            return catalog.PLANS
        if path == '/service/stations' and get:
            return service.stations(params.get('city'))
        if path == '/service/orders':
            if get:
                key = parse_id(params['vehicleId']) if 'vehicleId' in params else None
                return service.orders(db, key)
            return service.book(db, data)
        match = re.fullmatch(r'/service/orders/([^/]+)(?:/(pay|cancel))?', path)
        if match:
            key, action = match.groups()
            if get and not action:
                return service.present(db, find(db, 'orders', key, '工单'))
            if not get and action:
                return service.change_status(db, key, action)

    if path.startswith(('/vehicles', '/chargers')):
        now = time.time()
        vehicles.settle_charges(db, now)
        if path == '/vehicles':
            if get:
                return [vehicles.vehicle(db, c, now) for c in db.execute('SELECT * FROM vehicles ORDER BY id')]
            return vehicles.add_vehicle(db, data, now)
        if path == '/chargers':
            if get:
                return [vehicles.charger(db, c) for c in db.execute('SELECT * FROM chargers ORDER BY id')]
            return vehicles.add_charger(db, data)
        match = re.fullmatch(r'/chargers/([0-9]+)', path)
        if get and match:
            return vehicles.charger(db, find(db, 'chargers', parse_id(match[1]), '充电桩'))
        match = re.fullmatch(r'/vehicles/([0-9]+)(?:/(.+))?', path)
        if match:
            car_id, action = parse_id(match[1]), match[2]
            car = find(db, 'vehicles', car_id, '车辆')
            if get:
                if not action:
                    return vehicles.vehicle(db, car, now)
                if action == 'specs':
                    return catalog.specifications(vehicles.vehicle(db, car, now))
                if action == 'events':
                    rows = db.execute("""SELECT id,action,createdAt FROM events WHERE vehicleId=?
                                         ORDER BY createdAt DESC,id DESC LIMIT 50""", (car_id,))
                    return [dict(row) for row in rows]
                if action == 'charging':
                    return vehicles.charging(db, car, None, data, now)
                if action == 'charging/history':
                    return vehicles.history(db, car)
            elif action in ('lock', 'windows', 'trunk', 'horn', 'lights'):
                return vehicles.control(db, car, action, data, now)
            elif action in ('charging/start', 'charging/stop'):
                return vehicles.charging(db, car, action.split('/')[1], data, now)
    raise ApiError('未找到该接口或请求方法不正确', 404)
