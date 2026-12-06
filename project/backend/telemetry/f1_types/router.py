import ctypes
import logging
from .header import PacketHeader
from .car_setup import PacketCarSetupData
from .car_telemetry import PacketCarTelemetryData
from .lap_data import PacketLapData
from .car_damage import PacketCarDamageData
from .session import PacketSessionData
from .participants import PacketParticipantsData
from .car_status import PacketCarStatusData
from .session_history import PacketSessionHistoryData
from .motion import PacketMotionData
from .car_telemetry2 import PacketCarTelemetry2Data
from .event import PacketEventData

logger = logging.getLogger(__name__)

# Map packet IDs to their corresponding ctypes structures
PACKET_TYPES = {
    0: PacketMotionData,
    1: PacketSessionData,
    3: PacketEventData,      # safety car, red flag, collisions ... (the engineer radio)
    4: PacketParticipantsData,
    7: PacketCarStatusData,

    2: PacketLapData,
    5: PacketCarSetupData,
    6: PacketCarTelemetryData,
    10: PacketCarDamageData,
    11: PacketSessionHistoryData,
    16: PacketCarTelemetry2Data,
}

def parse_packet(data: bytes):
    """
    Reads the first 29 bytes to determine packet ID,
    then parses the entire byte array into the correct ctypes Structure.
    """
    if len(data) < 29:
        return None, None
        
    # Read just the header first
    header = PacketHeader.from_buffer_copy(data[:29])
    packet_id = header.m_packetId
    
    # Check if we support this packet type
    if packet_id in PACKET_TYPES:
        packet_class = PACKET_TYPES[packet_id]
        if len(data) >= ctypes.sizeof(packet_class):
            try:
                # Magic: Map the raw bytes directly to the Python object!
                packet = packet_class.from_buffer_copy(data)
                return packet_id, packet
            except Exception as e:
                logger.error(f"Failed to parse packet ID {packet_id}: {e}")
                return packet_id, None
        else:
            # Pad the data if it's smaller (e.g., from an older F1 game version)
            # F1 packet sizes often change slightly between years
            padded_data = data.ljust(ctypes.sizeof(packet_class), b'\x00')
            try:
                packet = packet_class.from_buffer_copy(padded_data)
                return packet_id, packet
            except Exception as e:
                logger.error(f"Failed to parse padded packet ID {packet_id}: {e}")
                return packet_id, None
    
    return packet_id, None
