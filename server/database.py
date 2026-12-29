"""A single SQLite file holds all mutable demo state. Seed once per database."""
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from .catalog import PLANS

SCHEMA = """
CREATE TABLE IF NOT EXISTS preferences (
    id INTEGER PRIMARY KEY, city TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS vehicles (
    id INTEGER PRIMARY KEY, brand TEXT NOT NULL, model TEXT NOT NULL,
    plate TEXT UNIQUE NOT NULL, owner TEXT NOT NULL DEFAULT '林沐',
    battery REAL NOT NULL DEFAULT 78 CHECK (battery BETWEEN 0 AND 100),
    mileage INTEGER NOT NULL DEFAULT 0, locked INTEGER NOT NULL DEFAULT 1,
    windows INTEGER NOT NULL DEFAULT 0, trunk INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, vehicleId INTEGER NOT NULL REFERENCES vehicles(id),
    action TEXT NOT NULL, createdAt TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chargers (
    id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, power REAL NOT NULL,
    location TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS charges (
    id INTEGER PRIMARY KEY, vehicleId INTEGER NOT NULL REFERENCES vehicles(id),
    chargerId INTEGER NOT NULL REFERENCES chargers(id), started REAL NOT NULL,
    startBattery REAL NOT NULL, target REAL NOT NULL,
    ended REAL, endBattery REAL, status TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS active_vehicle ON charges(vehicleId) WHERE ended IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS active_charger ON charges(chargerId) WHERE ended IS NULL;
CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY, vehicleId INTEGER NOT NULL REFERENCES vehicles(id),
    type TEXT NOT NULL, stationId INTEGER NOT NULL, date TEXT NOT NULL, time TEXT NOT NULL,
    contact TEXT NOT NULL, phone TEXT NOT NULL, plans TEXT NOT NULL,
    price INTEGER NOT NULL, days INTEGER NOT NULL, status TEXT NOT NULL,
    createdAt TEXT NOT NULL, signature TEXT NOT NULL DEFAULT '',
    requestId TEXT UNIQUE, requestHash TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS active_booking ON orders(vehicleId,date,time)
    WHERE status IN ('已预约','待支付');
"""


@contextmanager
def transaction(path):
    with closing(sqlite3.connect(path, timeout=8)) as db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        with db:
            # One short transaction per local request, including automatic charge completion.
            db.execute('BEGIN IMMEDIATE')
            yield db


def initialize(path):
    Path(path).parent.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(path)) as db:
        db.executescript(SCHEMA)
    with transaction(path) as db:
        if db.execute('SELECT id FROM preferences').fetchone():
            return
        db.execute("INSERT INTO preferences VALUES (1, '天津市')")
        db.execute("""INSERT INTO vehicles (brand,model,plate,mileage)
                      VALUES ('曜行','曜行 S7','津AD68888',12860)""")
        db.execute("""INSERT INTO chargers (name,power,location)
                      VALUES ('家庭充电桩',7,'地下车库 B1')""")
        now = datetime.now().replace(microsecond=0)
        db.execute("INSERT INTO events (vehicleId,action,createdAt) VALUES (1,'已上锁',?)",
                   (str(now - timedelta(minutes=12)),))
        for days, initial, final in [(6, 42, 90), (2, 35, 88)]:
            stop = (now - timedelta(days=days)).timestamp()
            start = stop - (final - initial) * 0.9 / 7 * 30
            db.execute("""INSERT INTO charges
                       (vehicleId,chargerId,started,startBattery,target,ended,endBattery,status)
                       VALUES (1,1,?,?,?,?,?,'已完成')""", (start, initial, final, stop, final))
        for days, kind, fee, plans in [(183, '车辆维修', 480, PLANS[:1]), (26, '常规保养', 299, [])]:
            visit = now.date() - timedelta(days=days)
            db.execute("""INSERT INTO orders
                       (id,vehicleId,type,stationId,date,time,contact,phone,plans,price,days,status,createdAt)
                       VALUES (?,1,?,1,?,'10:30','林沐','13800000000',?,?,1,'已完成',?)""",
                       (f'WB{visit:%Y%m%d}0001', kind, str(visit), json.dumps(plans), fee,
                        str(now - timedelta(days=days + 3))))
