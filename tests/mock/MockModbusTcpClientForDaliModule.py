"""Implementation of MockModbusTcpClientForDaliModule."""

import logging

from pymodbus.pdu import ModbusPDU

from .MockModbusPDU import MockModbusPDU
from .MockModbusTcpClient import MockModbusTcpClient

log = logging.getLogger(__name__)


class MockModbusTcpClientForDaliModule(MockModbusTcpClient):
    """Mocked modbus tcp client for testing dali module."""

    def __init__(self, modbus_tcp_client_mock) -> None:
        """Initialize the mock modbus tcp client for dali module."""
        log.info("Initializing MockModbusTcpClientForDaliModule")
        super().__init__(modbus_tcp_client_mock, {641: 1})

    def initialize_state(self) -> None:
        """Initialize the state."""
        log.info("Initializing state")
        self._input_registers = [0, 0, 0]
        self._holding_registers = [0, 0, 0]
        self._discrete_inputs = []
        self._coils = []

    def read_input_registers(self, address=0, count=2) -> ModbusPDU:
        """Read the input registers."""
        if address >= 4096:
            log.debug("Reading special registers >0x1000")
            return super().read_input_registers(address, count)
        log.debug("Reading input registers")
        response = MockModbusPDU()
        response.registers = self._input_registers[address : address + count]
        log.debug("Read input registers: %s", response.registers)
        return response

    def write_registers(self, address, values) -> None:
        """Write the registers."""
        log.debug("Writing registers: %d %s", address, values)
        super().write_registers(address, values)
        if self.transmit_request():
            log.debug("Received transmit request, acknowledging")
            self.acknowledge_transmit_request()
            self.simulate_dali_response()
            log.debug("Updated input registers: %d", self._input_registers[0])

    def transmit_request(self) -> bool:
        """Check if the transmit request bit is set."""
        return self._holding_registers[0] & 1 != self._input_registers[0] & 1

    def acknowledge_transmit_request(self) -> None:
        """Acknowledge the transmit request."""
        self._input_registers[0] = (
            self._input_registers[0] & 254 | self._holding_registers[0] & 1
        )

    def simulate_dali_response(self) -> None:
        """Execute the dali response."""
        c = self._holding_registers[0] & 255
        d0 = self._holding_registers[0] >> 8
        d1 = self._holding_registers[1] & 255
        d2 = self._holding_registers[1] >> 8
        d3 = self._holding_registers[2] & 255
        d4 = self._holding_registers[2] >> 8
        dali_response = (c, d0, d1, d2, d3, d4)
        log.info("Dali response: %s", dali_response)
        if d4 != 0:
            log.info("Executing Extended Command")
            command = d4
            self.execute_extended_command(command)
        else:
            log.info("Executing Dali Command")
            command = d0

    def execute_extended_command(self, command: int) -> None:
        """Execute the extended command."""
        s = self._input_registers[0] & 255
        d0 = self._input_registers[0] >> 8
        d1 = self._input_registers[1] & 255
        d2 = self._input_registers[1] >> 8
        d3 = self._input_registers[2] & 255
        d4 = self._input_registers[2] >> 8
        match command:
            case 6:
                log.info("Executing Query Short Address Present Command 0x06")
                d0 = 132
                d1 = 0
                d2 = 68
                d3 = 36
                d4 = 20
            case 7:
                log.info("Executing Query Short Address Present Command 0x07")
                d0 = 17
                d1 = 0
                d2 = 33
                d3 = 65
                d4 = 129
        s = (s | self._holding_registers[0] & 2) ^ 2
        self._input_registers[0] = d0 << 8 | s
        self._input_registers[1] = d2 << 8 | d1
        self._input_registers[2] = d4 << 8 | d3

    def execute_dali_command(self, command: int) -> None:
        """Execute the dali command."""
