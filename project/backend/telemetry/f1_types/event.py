"""Event packet (id 3, 45 bytes): notable things that happen in a session. The details are a union, read
according to the four-letter event code. The engineer radio uses the safety car, red flag and collision events;
`decode()` turns a packet into (code, {details})."""
import ctypes

from .header import PacketHeader


class _P(ctypes.LittleEndianStructure):
    _pack_ = 1


class FastestLap(_P):
    _fields_ = [("vehicleIdx", ctypes.c_uint8), ("lapTime", ctypes.c_float)]


class Retirement(_P):
    _fields_ = [("vehicleIdx", ctypes.c_uint8), ("reason", ctypes.c_uint8)]


class DRSDisabled(_P):
    _fields_ = [("reason", ctypes.c_uint8)]


class VehicleOnly(_P):       # TeamMateInPits, RaceWinner, DriveThroughPenaltyServed
    _fields_ = [("vehicleIdx", ctypes.c_uint8)]


class Penalty(_P):
    _fields_ = [("penaltyType", ctypes.c_uint8), ("infringementType", ctypes.c_uint8), ("vehicleIdx", ctypes.c_uint8),
                ("otherVehicleIdx", ctypes.c_uint8), ("time", ctypes.c_uint8), ("lapNum", ctypes.c_uint8),
                ("placesGained", ctypes.c_uint8)]


class SpeedTrap(_P):
    _fields_ = [("vehicleIdx", ctypes.c_uint8), ("speed", ctypes.c_float), ("isOverallFastestInSession", ctypes.c_uint8),
                ("isDriverFastestInSession", ctypes.c_uint8), ("fastestVehicleIdxInSession", ctypes.c_uint8),
                ("fastestSpeedInSession", ctypes.c_float)]


class StartLights(_P):
    _fields_ = [("numLights", ctypes.c_uint8)]


class StopGoPenaltyServed(_P):
    _fields_ = [("vehicleIdx", ctypes.c_uint8), ("stopTime", ctypes.c_float)]


class Flashback(_P):
    _fields_ = [("flashbackFrameIdentifier", ctypes.c_uint32), ("flashbackSessionTime", ctypes.c_float)]


class Buttons(_P):
    _fields_ = [("buttonStatus", ctypes.c_uint32)]


class Overtake(_P):
    _fields_ = [("overtakingVehicleIdx", ctypes.c_uint8), ("beingOvertakenVehicleIdx", ctypes.c_uint8)]


class SafetyCar(_P):
    # safetyCarType: 0 none, 1 full, 2 virtual, 3 formation lap; eventType: 0 deployed, 1 returning, 2 returned,
    # 3 resume race
    _fields_ = [("safetyCarType", ctypes.c_uint8), ("eventType", ctypes.c_uint8)]


class Collision(_P):
    _fields_ = [("vehicle1Idx", ctypes.c_uint8), ("vehicle2Idx", ctypes.c_uint8), ("severity", ctypes.c_uint8)]


class EventDataDetails(ctypes.Union):
    _pack_ = 1
    _fields_ = [("FastestLap", FastestLap), ("Retirement", Retirement), ("DRSDisabled", DRSDisabled),
                ("Vehicle", VehicleOnly), ("Penalty", Penalty), ("SpeedTrap", SpeedTrap), ("StartLights", StartLights),
                ("StopGoPenaltyServed", StopGoPenaltyServed), ("Flashback", Flashback), ("Buttons", Buttons),
                ("Overtake", Overtake), ("SafetyCar", SafetyCar), ("Collision", Collision)]


class PacketEventData(ctypes.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [
        ("m_header", PacketHeader),
        ("m_eventStringCode", ctypes.c_uint8 * 4),
        ("m_eventDetails", EventDataDetails),
    ]


# Which member of the union an event code uses (codes without details are not listed).
DETAILS = {"FTLP": "FastestLap", "RTMT": "Retirement", "DRSD": "DRSDisabled", "TMPT": "Vehicle", "RCWN": "Vehicle",
           "PENA": "Penalty", "SPTP": "SpeedTrap", "STLG": "StartLights", "DTSV": "Vehicle",
           "SGSV": "StopGoPenaltyServed", "FLBK": "Flashback", "BUTN": "Buttons", "OVTK": "Overtake",
           "SCAR": "SafetyCar", "COLL": "Collision"}


def decode(packet):
    """(event code, {details}) of an event packet, e.g. ("SCAR", {"safetyCarType": 1, "eventType": 0})."""
    try:
        code = bytes(packet.m_eventStringCode).decode("ascii", errors="ignore")
    except Exception:
        return "", {}
    member = DETAILS.get(code)
    if not member:
        return code, {}
    part = getattr(packet.m_eventDetails, member)
    return code, {name: getattr(part, name) for name, _type in part._fields_}
