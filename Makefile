S3_FQBN := esp32:esp32:esp32s3
FQBN ?= $(S3_FQBN)
TARGET := $(word 3,$(subst :, ,$(FQBN)))
BUILD := .build/$(TARGET)
EMBAND_FQBN ?= $(S3_FQBN)
EMBAND_BUILD ?= .build/emband
EMBAND_BLE_BUILD ?= .build/emband-ble
BOX3_FQBN := esp32:esp32:esp32s3box:USBMode=hwcdc
BOX3_BUILD ?= .build/box3-conversation
JOYSTICK_FQBN := esp32:esp32:esp32s3:USBMode=default,CDCOnBoot=default
JOYSTICK_Y_PIN ?= 5
CONVERSATION_PORT ?= 8770
CONVERSATION_MODEL ?= base.en
COMPANION_PORT ?= 8791

EMPATH_PYTHON ?= $(shell command -v python3)

.PHONY: check build qemu lint wokwi spice empath empath-communication empath-rehearsal empath-verify empath-verify-care empath-record-care emband emband-ble empath-conversation box3-conversation joystick-navigation joystick-check

check: qemu lint spice

build:
	arduino-cli compile --fqbn '$(FQBN)' --build-path '$(abspath $(BUILD))' firmware/bringup

qemu: build
	python3 scripts/qemu-smoke.py '$(TARGET)' '$(BUILD)/bringup.ino.merged.bin'

lint:
	wokwi-cli lint --offline --warnings-as-errors .

wokwi: lint
	$(MAKE) build FQBN=$(S3_FQBN)
	wokwi-cli . --scenario wokwi-smoke.yaml --timeout 10000

spice:
	ngspice -b circuits/rc-lowpass.cir

empath:
	PYTHONDONTWRITEBYTECODE=1 python3 empath/server.py

empath-communication:
	PYTHONDONTWRITEBYTECODE=1 python3 empath/server.py --communication-only

empath-conversation:
	PYTHONDONTWRITEBYTECODE=1 '$(EMPATH_PYTHON)' empath/server.py --port '$(CONVERSATION_PORT)' --model '$(CONVERSATION_MODEL)' $(if $(COMMUNICATION_ONLY),--communication-only) $(if $(COMPANION_BIND),--companion-bind '$(COMPANION_BIND)' --companion-port '$(COMPANION_PORT)')

empath-rehearsal:
	PYTHONDONTWRITEBYTECODE=1 python3 empath/rehearsal.py

empath-verify:
	uv run --isolated --with playwright==1.65.2 python3 empath/verify.py --server-python '$(EMPATH_PYTHON)' $(if $(USB),--usb '$(USB)')

empath-verify-care:
	uv run --isolated --with playwright==1.65.2 python3 empath/verify_care.py --server-python '$(EMPATH_PYTHON)' $(if $(USB),--usb '$(USB)') $(if $(MANUAL),--manual) $(if $(COMMUNICATION_ONLY),--communication-only) $(if $(WEBKIT),--webkit)

empath-record-care:
	uv run --isolated --with playwright==1.65.2 --with pillow==11.3.0 python3 empath/record_care_demo.py --server-python '$(EMPATH_PYTHON)'

emband:
	arduino-cli compile --fqbn '$(EMBAND_FQBN)' $(if $(EMBAND_PULSE_PIN),--build-property 'compiler.cpp.extra_flags=-DEMPATH_PULSE_PIN=$(EMBAND_PULSE_PIN)') --build-path '$(abspath $(EMBAND_BUILD))' firmware/emband

emband-ble:
	arduino-cli compile --fqbn '$(EMBAND_FQBN)' --build-path '$(abspath $(EMBAND_BLE_BUILD))' firmware/emband_ble

box3-conversation:
	arduino-cli compile --fqbn '$(BOX3_FQBN)' --build-path '$(abspath $(BOX3_BUILD))' firmware/box3_conversation

joystick-navigation:
	arduino-cli compile --fqbn '$(JOYSTICK_FQBN)' --build-property 'compiler.cpp.extra_flags=-DEMPATH_JOYSTICK_Y_PIN=$(JOYSTICK_Y_PIN)' --build-path '$(abspath .build/joystick-navigation)' firmware/joystick_navigation

joystick-check: joystick-navigation
	c++ -std=c++17 -Wall -Wextra -Werror firmware/joystick_navigation/tests/navigation_test.cpp -o .build/joystick-navigation-test
	.build/joystick-navigation-test
	ngspice -b firmware/joystick_navigation/joystick-input.cir
