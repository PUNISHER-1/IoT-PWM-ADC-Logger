from machine import Pin, PWM, ADC, Timer
import time
import network
import urequests
import ubluetooth
import ujson
import os
import _thread
import esp32

# Pin, PWM, ADC, etc. define
led = Pin(2, Pin.OUT)
pwm_pin = Pin(18)
pwm = PWM(pwm_pin)

pwm.freq(1)
duty_cycle = 1 # initial duty cycle, counter, stepsize
step_size = 1
counter = 0

adc = ADC(Pin(34))
adc.atten(ADC.ATTN_11DB) # 11 dB attenuation for input voltage range 0 to 3.9V

adc_values = [] # list to store values on adc pin 
adc_sampling_rate = 1000
adc_timer = Timer(0)

def sample_adc(timer): # fun that read adc value and append it to list 
    adc_value = adc.read()
    adc_values.append(adc_value)

def print_adc_values(): # fun that will be called in main while loop to print last adc value present in list on to console 
    if adc_values:
        print(f"ADC Value: {adc_values[-1]}")
        adc_values.clear()

adc_timer.init(period=1, mode=Timer.PERIODIC, callback=sample_adc) # set hardware timer to periodically call sample_adc function 

# NVS storage functions using esp32 module
nvs_handle = esp32.NVS("storage")  # Create a new NVS handle

def read_step_size():
    global step_size
    try:
        step_size = nvs_handle.get_i32("step_size")  # Read the value of stepsize from NVS
        print(f"Step size loaded from NVS: {step_size}")
    except OSError:
        print("No step size found in NVS, using default step size of 1.")
        step_size = 1  
def write_step_size(value): # function to write step size recieved via ble to nvs 
    try:
        nvs_handle.set_i32("step_size", value) 
        nvs_handle.commit() 
        print(f"Step size saved to NVS: {value}")
    except Exception as e:
        print("Error writing to NVS:", e)


read_step_size() # calling read step size fun at start to define step size if present earlier 

# BLE Configuration
class BLE:
    def __init__(self):
        self.ble = ubluetooth.BLE()
        self.ble.active(True)
        self.ble.irq(self.ble_irq)
        # custom uuids 
        self.service_uuid = ubluetooth.UUID("12345678-1234-5678-1234-56789abcdef0") 
        self.tx_char_uuid = ubluetooth.UUID("12345678-1234-5678-1234-56789abcdef1")
        self.rx_char_uuid = ubluetooth.UUID("12345678-1234-5678-1234-56789abcdef2")

        # Characteristics
        self.tx_char = (self.tx_char_uuid, ubluetooth.FLAG_READ | ubluetooth.FLAG_NOTIFY)
        self.rx_char = (self.rx_char_uuid, ubluetooth.FLAG_WRITE)

        self.service = (self.service_uuid, (self.tx_char, self.rx_char))
        self.services = (self.service,)

        ((self.tx_handle, self.rx_handle),) = self.ble.gatts_register_services(self.services)

        # Write initial values to the TX characteristic
        self.ble.gatts_write(self.tx_handle, self.format_data(duty_cycle, counter, step_size))

        self.connections = set()
        self.advertise()

    def ble_irq(self, event, data):
        if event == 1: # this if for to display message that mobile is connected 
            conn_handle, _, _ = data
            self.connections.add(conn_handle)
            print("Client connected")

        elif event == 2:  # this if for to display message that mobile is disconnected 
            conn_handle, _, _ = data
            self.connections.remove(conn_handle)
            print("Client disconnected")
            self.advertise()

        elif event == 3:  # this stores and update current stepsize recieve from mobile 
            conn_handle, value_handle = data
            if value_handle == self.rx_handle:
                new_step_size = self.ble.gatts_read(self.rx_handle)
                try:
                    new_step_size = int(new_step_size)
                    write_step_size(new_step_size)
                    global step_size
                    step_size = new_step_size
                    print(f"Step size updated to {new_step_size}")
                except ValueError:
                    print("Invalid step size received")

    def advertise(self): # defining name of ble 
        name = "ESP32-BLE"
        self.ble.gap_advertise(100, b'\x02\x01\x06' + bytearray((len(name) + 1, 0x09)) + name.encode('ascii'))

    def format_data(self, duty_cycle, counter, step_size): # defining format this format will be displayed over  mobile app
        return "DC={}, C={}, SS={}".format(duty_cycle, counter, step_size)

    def notify(self, duty_cycle, counter, step_size): # function that will  send data 
        for conn_handle in self.connections:
            formatted_data = self.format_data(duty_cycle, counter, step_size)
            self.ble.gatts_notify(conn_handle, self.tx_handle, formatted_data)

ble = BLE()  # creating ble object from ble class

# WiFi
SSID = "xxxxxxxxxxx"
PASSWORD = "xxxxxxxxxxxx"
SERVER_URL = "xxxxxxxxxxxxxxxx" # server to see message in json format like https://dweet

def connect_wifi():  # function to connect to wifi 
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(SSID, PASSWORD)

    print("Connecting to WiFi...", end="")
    while not wlan.isconnected():
        print(".", end="")
        time.sleep(1)
    print("\nConnected to WiFi!")
    print("IP Address:", wlan.ifconfig()[0])

def send_data(): # function to send data over server 
    global duty_cycle, counter
    try:
        response = urequests.post(SERVER_URL, json={'duty_cycle': duty_cycle, 'counter': counter})
        print("Data sent to server:", response.json())
    except Exception as e:
        print("Failed to send data:", e)

# function that will create WiFi and Bluetooth thread to run it over seperate cores of esp 
def wifi_and_ble_thread():
    connect_wifi()
    while True:
        ble.notify(duty_cycle, counter, step_size)
        send_data()
        time.sleep(0.5)

# function that will create pwm adc thread that will print counter dutycycle stepsize to terminal and will glow led after achieving 100% duty cycle 
def pwm_adc_thread():
    global duty_cycle, counter
    while True:
        pwm.duty(int(duty_cycle * 1023 / 100))
        print_adc_values()
        print(f"Duty Cycle: {duty_cycle}%, Counter: {counter}, Step Size: {step_size}")

        duty_cycle += step_size
        if duty_cycle > 100:
            duty_cycle = 1
            counter += 1

            led.value(1)
            time.sleep(2)
            led.value(0)

        time.sleep(1)

# Thread start that starts both threads 
_thread.start_new_thread(wifi_and_ble_thread, ())
_thread.start_new_thread(pwm_adc_thread, ())

# The main loop can handle other tasks or just sleep
while True:
    time.sleep(1)
