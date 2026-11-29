BOX3_FQBN := esp32:esp32:esp32s3box:USBMode=hwcdc
BOX3_BUILD ?= .build/box3-conversation

EMPATH_PYTHON ?= $(shell command -v python3)

.PHONY: check empath empath-communication empath-verify empath-verify-care empath-record-care box3-conversation

check:
	PYTHONDONTWRITEBYTECODE=1 '$(EMPATH_PYTHON)' -m unittest discover -s empath -p 'test_*.py'

empath:
	PYTHONDONTWRITEBYTECODE=1 python3 empath/server.py

empath-communication:
	PYTHONDONTWRITEBYTECODE=1 python3 empath/server.py --communication-only

empath-verify:
	PYTHONDONTWRITEBYTECODE=1 uv run --isolated --with playwright==1.65.2 python3 empath/verify.py --server-python '$(EMPATH_PYTHON)'

empath-verify-care:
	PYTHONDONTWRITEBYTECODE=1 uv run --isolated --with playwright==1.65.2 python3 empath/verify_care.py --server-python '$(EMPATH_PYTHON)' $(if $(COMMUNICATION_ONLY),--communication-only) $(if $(WEBKIT),--webkit)

empath-record-care:
	uv run --isolated --with playwright==1.65.2 --with pillow==11.3.0 python3 empath/record_care_demo.py --server-python '$(EMPATH_PYTHON)'

box3-conversation:
	arduino-cli compile --fqbn '$(BOX3_FQBN)' --build-path '$(abspath $(BOX3_BUILD))' firmware/box3_conversation
