import os
import serial
import serial.tools.list_ports
import time
from controllers.led_interface import LEDInterface

'''
LED Controller for Controlling LED board
Written by Sai Keshav Sasanapuri, Cecelia Ahrens, and Mallory Bridge

Light hardware (Project Kairo, Shrieve Industries):
    ESP32-S3 DevKitC (native USB-Serial-JTAG) running the puck firmware,
    which translates these lines to two AL8860 constant-current drivers,
    the band switches and the output-enable interlock.

The serial contract is unchanged:
    "<wavelength>,<intensity>\n"  turn a band on  (Kairo always sends 100)
    "0,0\n"                       all off
at 115200 baud on the S3's native USB port.
'''
class LEDController(LEDInterface):

    # Port descriptions that identify the ESP32-S3 DevKitC's native
    # USB-Serial-JTAG port (macOS: /dev/cu.usbmodemXXXX).
    PORT_MARKERS = ("USB JTAG-serial", "USB-Serial-JTAG", "USB Serial")

    """Initialize and connect to LED board"""
    def __init__(self):
        """Open up the connection to the LED puck's serial port"""
        try:
            port_number = self._find_port()
            if port_number is None:
                raise ValueError("LEDs not found")

            self.led_connection = serial.Serial(port_number, 115200)

            if not self.led_connection.isOpen():
                self.led_connection.open()
        except (serial.SerialException, ValueError) as e:
            raise ValueError(e)

    @classmethod
    def _find_port(cls):
        """KAIRO_LED_PORT env var wins; else the first S3 native-USB port."""
        env_port = os.environ.get("KAIRO_LED_PORT")
        if env_port:
            return env_port
        for port in serial.tools.list_ports.comports():
            description = (port.description or "").lower()
            if any(marker.lower() in description for marker in cls.PORT_MARKERS):
                return port.device
        return None

    def disconnect(self):
        """Close the connection to the LED puck"""
        self.led_connection.close()

    def turn_on(self, wavelength):
        """
        Turn on a specific LED using wavelength
        The LED board accepts commands written as:
            'wavelength,intensity\n'
        For our purposes, the intensity will always be 100
        """
        command = (wavelength + ',100\n')
        self.led_connection.write((wavelength + ',100\n').encode())

    def turn_off(self):
        """Turn off all LEDs"""
        self.led_connection.write('0,0\n'.encode())


if __name__ == '__main__':
    lc = LEDController()
    
    for x in lc.wavelength_list:
        lc.turn_on(x)
        time.sleep(0.5)

    lc.turn_off()
