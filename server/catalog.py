"""Deterministic offline data for weather, stations, specifications and traffic analysis."""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from .common import require

# 今日天气、温度、最高、最低、湿度、风速及接下来六天。
CITIES = {
    '天津市': ('晴间多云', 24, 28, 18, 56, 12, '晴 多云 小雨 阴 晴 晴'),
    '北京市': ('晴', 26, 30, 17, 39, 9, '多云 晴 多云 小雨 晴 晴'),
    '上海市': ('小雨', 21, 24, 19, 82, 15, '小雨 阴 晴 晴 晴间多云 多云'),
    '杭州市': ('多云', 23, 27, 17, 67, 8, '晴 晴 小雨 小雨 多云 晴'),
    '成都市': ('阴', 20, 25, 16, 71, 6, '阴 多云 小雨 阴 晴 多云'),
    '深圳市': ('晴', 29, 32, 23, 61, 13, '晴 多云 小雨 多云 晴 晴'),
    '哈尔滨市': ('小雪', -2, 2, -7, 68, 18, '小雪 阴 晴 晴 多云 阴'),
    '广州市': ('多云', 28, 31, 22, 74, 10, '小雨 小雨 多云 多云 晴 晴'),
}


def weather(city):
    require(city in CITIES, '暂不支持该城市')
    condition, temp, high, low, humidity, wind, following = CITIES[city]
    today = date.today()
    days = []
    for i, sky in enumerate([condition, *following.split()]):
        days.append(dict(date=(today + timedelta(days=i)).isoformat(), condition=sky,
                         high=high + (0, 1, 2, -2, -3, -1, 0)[i],
                         low=low + (0, 1, 1, -1, -2, -2, 0)[i]))
    return dict(city=city, condition=condition, temp=temp, high=high, low=low,
                humidity=humidity, wind=wind, forecast=days)


DISTRICTS = (
    ('河西', '滨海'), ('朝阳', '海淀'), ('浦东', '静安'), ('滨江', '西湖'),
    ('高新', '锦江'), ('南山', '福田'), ('道里', '南岗'), ('天河', '海珠'),
)
STATIONS = []
for city, districts in zip(CITIES, DISTRICTS):
    for district, street in zip(districts, ['星海路 18 号', '云杉路 26 号']):
        STATIONS.append(dict(id=len(STATIONS) + 1, city=city, name=f'曜行汽车 · {district} 4S 店',
                             address=f'{city}{district}区{street}'))

PLANS = [
    dict(id=1, part='前制动片', category='制动系统', price=480, days=1),
    dict(id=2, part='空调滤芯', category='空调系统', price=160, days=1),
    dict(id=3, part='前挡风玻璃', category='车身维修', price=1280, days=2),
    dict(id=4, part='右前轮胎', category='车轮系统', price=860, days=1),
]


def specifications(car):
    groups = {
        '基本信息': {'车主姓名': car['owner'], '车辆品牌': car['brand'],
                 '车架号': f"DEMO{car['id']:013d}"},
        '电动机信息': {'总功率': '250 kW', '总扭矩': '460 N·m'},
        '电池信息': {'电池容量': f"{car['capacity']} kWh", '电池品牌': '星源动力',
                 '百公里耗电量': '15.0 kWh/100 km'},
        '车身信息': {'长宽高': '4980 × 1960 × 1450 mm', '轴距': '2980 mm',
                 '前 / 后轮距': '1680 / 1690 mm', '整备质量': '2080 kg', '后备厢容积': '480 L'},
        '底盘 / 转向信息': {'驱动形式': '后置后驱', '前悬挂类型': '双叉臂独立悬挂',
                      '后悬挂类型': '多连杆独立悬挂', '转向助力形式': '电动助力'},
        '车轮 / 制动信息': {'前 / 后制动器类型': '通风盘式 / 盘式', '驻车制动类型': '电子驻车',
                      '前轮胎规格': '245/45 R19', '后轮胎规格': '265/40 R19',
                      '轮毂材质': '铝合金', '备胎规格': '无备胎，配补胎套装'},
    }
    return [dict(title=title, items=[dict(label=k, value=v) for k, v in fields.items()])
            for title, fields in groups.items()]


def make_samples():
    """Create synthetic data that includes multi-car owners and repeat violations."""
    owners, cars, violations = [], [], []
    for decade, size, count in [(1970, 35, 7), (1980, 47, 12), (1990, 64, 20)]:
        for index in range(size):
            if index % 5 != 1:
                owners.append(dict(id=len(owners) + 1, birthYear=decade + index % 10))
            cars.append(dict(id=len(cars) + 1, ownerId=len(owners)))
            if index * 17 % size < count:
                violations.append(dict(id=len(violations) + 1, carId=len(cars)))
                if index == 0:
                    violations.append(dict(id=len(violations) + 1, carId=len(cars)))
    return dict(owners=owners, cars=cars, violations=violations)


SAMPLES = make_samples()


def summarize(owners, cars, violations):
    def percent(n, total):
        if not total:
            return 0.0
        return float((Decimal(n * 100) / total).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))

    owner_years = {o['id']: o['birthYear'] for o in owners}
    flagged = {v['carId'] for v in violations}
    rows = []
    for start in (1970, 1980, 1990):
        group = {c['id'] for c in cars if start <= owner_years.get(c['ownerId'], 0) < start + 10}
        total = len(group)
        bad = len(group & flagged)
        clean = total - bad
        rows.append(dict(group=f'{start % 100}后', total=total, violated=bad, clean=clean,
                         violationRate=percent(bad, total), cleanRate=percent(clean, total)))
    return rows
