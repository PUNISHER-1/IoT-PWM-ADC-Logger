This project is a MicroPython application for the ESP32 microcontroller that controls a PWM signal, samples an ADC, and communicates with a mobile device via Bluetooth Low Energy (BLE) and a server via Wi-Fi. It's designed to be a versatile tool for controlling and monitoring hardware remotely.

Key Features
PWM Control: Generates a Pulse Width Modulation signal with a controllable duty cycle that can be adjusted via BLE.

ADC Monitoring: Reads analog values from a specified pin at a high sampling rate using a hardware timer.

Bluetooth Low Energy (BLE): Allows a mobile device to connect to the ESP32 to receive real-time data and send commands (e.g., to adjust the PWM step size).

Wi-Fi Connectivity: Connects to a Wi-Fi network to send sensor and control data to a web server.

Non-Volatile Storage (NVS): Stores the PWM step size in the ESP32's flash memory, so it persists even after a reboot.

Multi-threading: Utilizes separate threads for handling Wi-Fi/BLE communication and the core PWM/ADC logic, ensuring smooth, non-blocking operation.

Dependencies
MicroPython: The firmware for the ESP32.

Built-in Modules: machine, time, network, urequests, ubluetooth, ujson, os, _thread, esp32. These are standard modules in recent MicroPython builds for the ESP32.
