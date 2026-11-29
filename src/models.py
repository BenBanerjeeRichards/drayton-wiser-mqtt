from enum import Enum
from pydantic import BaseModel
from typing_extensions import Literal


class BoostHeatingRequest(BaseModel):
    temperature: float
    duration_minutes: int


class BoostHotWaterRequest(BaseModel):
    duration_minutes: int


ControlSource = Literal["Boost", "Schedule", "Away", "Eco", "ManualOverride", "Manual", "FromManualOverrideDuringAway", "FromBoostDuringAway"]


class Config(BaseModel):
    mqtt_username: str | None
    mqtt_password: str | None
    mqtt_host: str | None
    mqtt_port: int | None
    wiser_ip: str
    wiser_secret: str
    disable_mqtt: bool = False


class HeatingChannelState(BaseModel):
    id: int
    is_firing: bool
    demand_percent: int
    room_ids: list[int]


class HotWaterChannelState(BaseModel):
    id: int
    is_firing: bool
    control_source: ControlSource
    boost_ends_at_unix: int | None
    schedule_id: int | None


class RoomState(BaseModel):
    id: int
    name: str
    room_stat_id: int | None = None
    current_temperature: float
    setpoint_temperature: float
    demand_percent: int
    is_firing: bool
    control_source: ControlSource
    schedule_id: int | None
    boost_ends_at_unix: int | None = None
    next_schedule_unix: int | None = None
    # next_setpoint_unix will be None if away mode is active or in manual control
    # it consolidates all logic around boost, schedules etc in one place
    next_setpoint_unix: int | None


class RoomStatState(BaseModel):
    id: int
    temperature: float
    humidity: int

class WiserScheduleSetpoint(BaseModel):
    hour: int
    minutes: int
    temperature: float

    @staticmethod
    def from_wiser(setpoint: "SetPoint") -> WiserScheduleSetpoint:
        time_str = str(setpoint.Time)
        time_str = "0" + time_str if len(time_str) == 3 else time_str
        return WiserScheduleSetpoint(hour=int(time_str[:2]), minutes=int(time_str[2:]), temperature=setpoint.DegreesC / 10.0)

    def to_wiser(self) -> "Setpoint":
        time_int = int(f"{self.hour}{self.minutes}")
        temp = int(self.temperature * 100)
        return SetPoint(Time=time_int, DegreesC=temp)


class WiserSchedule(BaseModel):
    id: int
    type: str
    monday: list[WiserScheduleSetpoint]
    tuesday: list[WiserScheduleSetpoint]
    wednesday: list[WiserScheduleSetpoint]
    thursday: list[WiserScheduleSetpoint]
    friday: list[WiserScheduleSetpoint]
    saturday: list[WiserScheduleSetpoint]
    sunday: list[WiserScheduleSetpoint]

    def to_wiser(self) -> "Schedule":
        def convert_setpoints(points: list[WiserScheduleSetpoint]) -> "DaySchedule":
            converted = [p.to_wiser() for p in points]
            return DaySchedule(SetPoints=converted)

        return Schedule(id=self.id, Type=self.type, Monday=convert_setpoints(self.monday), Tuesday=convert_setpoints(self.tuesday),
                        Wednesday=convert_setpoints(self.wednesday), Thursday=convert_setpoints(self.thursday), Friday=convert_setpoints(self.friday),
                        Saturday=convert_setpoints(self.saturday), Sunday=convert_setpoints(self.sunday))



class WiserState(BaseModel):
    hot_water_channels: list[HotWaterChannelState]
    heating_channels: list[HeatingChannelState]
    rooms: list[RoomState]
    room_stats: list[RoomStatState]
    schedules: list[WiserSchedule]


# Below is the structure of the Wiser data
# Gemini generated from single request
# will need to refine this as we find out all the optional fields


class SetpointOrigin(str, Enum):
    SCHEDULE = "FromSchedule"
    MANUAL_OVERRIDE = "FromManualOverride"
    MANUAL_OVERRIDE_AWAY = "FromManualOverrideDuringAway"
    BOOST = "FromBoost"
    NO_CONTROL = "FromNoControl"
    AWAY = "FromAwayMode"
    ECO_IQ = "FromEcoIQ"
    MANUAL_MODE = "FromManualMode"
    FROM_BOOST_DURING_AWAY = "FromBoostDuringAway"


class BoilerSettings(BaseModel):
    ControlType: str
    FuelType: str
    CycleRate: str
    OnOffHysteresis: int


class GeoPosition(BaseModel):
    Latitude: float
    Longitude: float


class LocalDateAndTime(BaseModel):
    Year: int
    Month: str
    Date: int
    Day: str
    Time: int


class BlockPublishing(BaseModel):
    RoomTimeSeries: bool
    EcoMode: bool
    BoilerOnOffEvent: bool
    HotWaterOnOffEvent: bool
    PercentageDemand: bool
    FotaProgress: bool
    SupportPackage: bool
    PairingToken: bool
    Notification: bool
    Describe: bool
    EntireDataModel: bool
    ScheduleUpdate: bool
    SmartPlugUpdate: bool
    LightUpdate: bool
    ShutterUpdate: bool
    TemperatureChangeEvent: bool
    EventSeriesDiagnostic: bool


class Reception(BaseModel):
    Rssi: int
    Lqi: int | None = None


# --- Main Component Models ---

class System(BaseModel):
    LocalDateAndTime: LocalDateAndTime


class Cloud(BaseModel):
    DetailedPublishing: bool
    EnableFullScheduleTelemetry: bool
    BlockPublishing: BlockPublishing
    WiserApiHost: str
    BootStrapApiHost: str


class HeatingChannel(BaseModel):
    id: int
    Name: str
    RoomIds: list[int]
    PercentageDemand: int
    DemandOnOffOutput: str
    HeatingRelayState: str
    IsSmartValvePreventingDemand: bool


class HotWater(BaseModel):
    id: int
    # Current HW schedule id being followed (check against Schedules)
    ScheduleId: int
    Mode: str
    AwayModeSuppressed: bool
    # are we heating hot water now?
    WaterHeatingState: Literal["On", "Off"]
    # Set when boost enabled
    OverrideWaterHeatingState: Literal["On", "Off"] | None = None
    # If a boost or override is active, this gives the time we return to the schedule
    OverrideTimeoutUnixTime: int | None = None
    # should be we heating now per schedule
    ScheduledWaterHeatingState: str
    HotWaterRelayState: Literal["On", "Off"]
    # Description of what is firing HW
    HotWaterDescription: SetpointOrigin


class Room(BaseModel):
    id: int
    ManualSetPoint: int | None = None
    # Where the set point comes from. FromNoControl => not used
    SetpointOrigin: SetpointOrigin
    OverrideType: str | None = None
    # If set we are not following the scheudle
    OverrideSetpoint: int | None = None
    # If a boost or override is active, this gives the time we return to the schedule
    OverrideTimeoutUnixTime: int | None = None
    # Lookup schedules in Schedules field by this id
    ScheduleId: int
    HeatingRate: int
    RoomStatId: int | None = None
    SmartValveIds: list[int] | None = None
    # Just the room name  (e.g. "Living Room")
    Name: str
    # Are we following the schedule (auto) or not
    Mode: Literal["Manual", "Auto"]
    DemandType: str | None = None
    WindowDetectionActive: bool
    # Room temperature effective for use for the control of the room
    # I guess that if you have TRV + stat, this will be the value of the stat not the TRV
    CalculatedTemperature: int
    # Evaluated set point from either schedule or overridee
    CurrentSetPoint: int
    # Used for proportional control. If big diff between current and setpoint, will be 100%
    # Otherwise will be smaller gap used to drive time or OT based modulation
    PercentageDemand: int | None = None
    # Does we show as 'firing'
    ControlOutputState: Literal['On', 'Off'] = 'Off'
    DisplayedSetPoint: int
    # If we were following the schedule, what should the setpoint be
    ScheduledSetPoint: int
    AwayModeSuppressed: bool = False
    # If set this room is not used, and a reason will be given
    Invalid: str | None = None


class Device(BaseModel):
    id: int
    NodeId: int
    ProductType: str
    ProductIdentifier: str
    ActiveFirmwareVersion: str
    ModelIdentifier: str
    DeviceLockEnabled: bool
    DisplayedSignalStrength: str
    ReceptionOfController: Reception
    ReceptionOfDevice: Reception | None = None
    PendingZigbeeMessageMask: int | None = None
    BindingsStatus: str
    ReportConfigStatus: str
    SerialNumber: str | None = None
    ProductModel: str | None = None
    OtaImageQueryCount: int | None = None
    BatteryVoltage: int | None = None
    BatteryLevel: str | None = None


class Zigbee(BaseModel):
    JPANCount: int
    NetworkChannel: int
    UpdateEBLState: str
    CurrentEBLFile: str
    TargetEBLFile: str
    UpdateAttempts: int
    ZigbeeModuleVersion: str
    ZigbeeEUI: str


class RoomStat(BaseModel):
    id: int
    SetPoint: int
    MeasuredTemperature: int
    MeasuredHumidity: int


class DeviceCapabilityMatrix(BaseModel):
    Roomstat: bool
    ITRV: bool
    SmartPlug: bool
    UFH: bool
    UFHFloorTempSensor: bool
    UFHDewSensor: bool
    HACT: bool
    LACT: bool
    Light: bool
    Shutter: bool
    LoadController: bool


class SetPoint(BaseModel):
    Time: int       # Schedule in HHMM in local time zone (e.g. 22:30 = 2230)
    DegreesC: int


class DaySchedule(BaseModel):
    SetPoints: list[SetPoint]


class Schedule(BaseModel):
    id: int
    Monday: DaySchedule
    Tuesday: DaySchedule
    Wednesday: DaySchedule
    Thursday: DaySchedule
    Friday: DaySchedule
    Saturday: DaySchedule
    Sunday: DaySchedule
    Type: str


# --- Root Model ---

class WiserRoot(BaseModel):
    HeatingChannel: list[HeatingChannel]
    HotWater: list[HotWater]
    Room: list[Room]
    RoomStat: list[RoomStat]
    Schedule: list[Schedule]
    System: System
