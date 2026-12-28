import datetime

import pytest

from auth import UserContext
from src.models import Schedule, DaySchedule, SetPoint, WiserSchedule, WiserScheduleSetpoint
from src.schedule_validation import validate_schedule_update, DAYS
from src.wiser_client import get_next_schedule_setpoint


def test_get_next_schedule():
    sp1 = SetPoint(DegreesC=10, Time=1000)
    sp2 = SetPoint(DegreesC=15, Time=1200)
    sp3 = SetPoint(DegreesC=20, Time=1730)
    sp4 = SetPoint(DegreesC=25, Time=2200)
    sp5 = SetPoint(DegreesC=30, Time=900)  # make very different for rollover check

    monday = DaySchedule(SetPoints=[sp1, sp2, sp3, sp4])
    tuesday = DaySchedule(SetPoints=[sp5, sp2, sp3, sp4])
    wednesday = DaySchedule(SetPoints=[sp1, sp2, sp3, sp4])
    thursday = DaySchedule(SetPoints=[sp1, sp2, sp3, sp4])
    friday = DaySchedule(SetPoints=[sp1, sp2, sp3, sp4])
    saturday = DaySchedule(SetPoints=[sp1, sp2, sp3, sp4])
    sunday = DaySchedule(SetPoints=[sp1, sp2, sp3, sp4])

    schedule = Schedule(Monday=monday, Tuesday=tuesday, Wednesday=wednesday, Thursday=thursday, Friday=friday,
                        Saturday=saturday,
                        Sunday=sunday, id=12, Type="X")

    dt1, t1 = get_next_schedule_setpoint(schedule=schedule,
                                         now=datetime.datetime(year=2026, month=1, day=2, hour=6, minute=0), minutes_offset=0)
    assert t1 == 1000
    assert dt1 == datetime.date(year=2026, month=1, day=2)

    dt2, t2 =  get_next_schedule_setpoint(schedule=schedule, now=datetime.datetime(year=2026, month=1, day=2, hour=23, minute=30), minutes_offset=0)
    assert t2 == 1000
    assert dt2 == datetime.date(year=2026, month=1, day=3)

    dt3, t3 =  get_next_schedule_setpoint(schedule=schedule, now=datetime.datetime(year=2026, month=1, day=5, hour=00, minute=10), minutes_offset=0)
    assert t3 == 1000
    assert dt3 == datetime.date(year=2026, month=1, day=5)

    dt4, t4 =  get_next_schedule_setpoint(schedule=schedule, now=datetime.datetime(year=2026, month=1, day=5, hour=23, minute=30), minutes_offset=0)
    assert t4 == 900
    assert dt4 == datetime.date(year=2026, month=1, day=6)


    # dt5, t5 = get_time_next_schedule_starts(schedule=schedule,
    #                                      dt=datetime.datetime(year=2026, month=1, day=2, hour=11, minute=30))
    # assert t5 == 1200
    # assert dt5 == datetime.date(year=2026, month=1, day=2)


def _week(**days) -> WiserSchedule:
    return WiserSchedule(id=1, type=days.pop("type", "Heating"), **{day: days.get(day, []) for day in DAYS})


def _sp(hour, minutes, temperature):
    return WiserScheduleSetpoint(hour=hour, minutes=minutes, temperature=temperature)


@pytest.mark.parametrize("time, degrees", [(0, 200), (5, 195), (700, 200), (705, -200), (1730, 1100), (2359, 50)])
def test_setpoint_round_trip(time, degrees):
    wiser = SetPoint(Time=time, DegreesC=degrees)
    assert WiserScheduleSetpoint.from_wiser(wiser).to_wiser() == wiser


def test_next_schedule_skips_empty_days_and_applies_offset():
    empty = DaySchedule(SetPoints=[])
    monday = DaySchedule(SetPoints=[SetPoint(Time=700, DegreesC=200)])
    schedule = Schedule(id=1, Type="Heating", Monday=monday, Tuesday=empty, Wednesday=empty, Thursday=empty,
                        Friday=empty, Saturday=empty, Sunday=empty)
    # 2026-01-05 is a Monday. 06:30 UTC is 07:30 local, so the next one is a week later
    now = datetime.datetime(year=2026, month=1, day=5, hour=6, minute=30)
    assert get_next_schedule_setpoint(schedule, now, 60) == (datetime.date(2026, 1, 12), 700)
    assert get_next_schedule_setpoint(schedule, now, 0) == (datetime.date(2026, 1, 5), 700)


def test_validation():
    admin = UserContext(groups=["admin"], name="a", given_name="a", family_name="a")
    other = UserContext(groups=["thermostat"], name="b", given_name="b", family_name="b")

    def week(*monday, type="Heating", value=20):
        normal = [_sp(hour, 0, value) for hour in (7, 9, 17, 22)]
        days = {day: normal for day in DAYS}
        if monday:
            days["monday"] = list(monday)
        return _week(type=type, **days)

    def monday(first, *, hour=7, value=20):
        return _sp(hour, 0, first), _sp(9, 0, value), _sp(17, 0, value), _sp(22, 0, value)

    current = week(*monday(23))

    assert validate_schedule_update(week(*monday(24)), current, admin) is None
    assert validate_schedule_update(week(*monday(-20)), current, admin) is None
    assert validate_schedule_update(week(*monday(24)), current, other)
    # an existing temperature can be kept
    assert validate_schedule_update(week(*monday(23, hour=8)), current, other) is None
    # out of order, duplicated and invalid times
    assert validate_schedule_update(week(*monday(20, hour=10)), current, admin)
    assert validate_schedule_update(week(*monday(20, hour=9)), current, admin)
    assert validate_schedule_update(week(*monday(20, hour=24)), current, admin)
    # there must be exactly 4 changes a day
    assert validate_schedule_update(week(*monday(20)[:3]), current, admin)
    assert validate_schedule_update(week(*monday(20), _sp(23, 0, 20)), current, admin)
    assert validate_schedule_update(_week(), current, admin)
    assert validate_schedule_update(week(type="HotWater", value=110), current, admin)

    hot_water = week(type="HotWater", value=110)
    assert validate_schedule_update(hot_water, hot_water, admin) is None
    assert validate_schedule_update(week(type="HotWater"), hot_water, admin)
