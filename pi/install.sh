#!/usr/bin/env bash
# One-time setup on the Raspberry Pi. Run from the repo folder:   bash pi/install.sh
# Needs internet once (packages + ~60 MB of models). Safe to re-run.
set -euo pipefail
cd "$(dirname "$0")/.."
REPO="$(pwd)"
VENV="$HOME/binjamin-venv"

echo "== 1/5 system packages (camera, GPIO, SPI)"
sudo apt-get update
sudo apt-get install -y python3-venv python3-picamera2 python3-gpiozero python3-lgpio \
  python3-spidev python3-numpy python3-pil libportaudio2
# pigpio: hardware-timed servo pulses (steady arms). Works on a Pi 4 (not a Pi 5); optional.
if sudo apt-get install -y pigpio python3-pigpio; then
  sudo systemctl enable --now pigpiod || echo "   pigpiod didn't start: arms use software pulses (may jitter)"
else
  echo "   no pigpio package: arms use software pulses (may jitter)"
fi

echo "== 2/5 turn on SPI (for the screen)"
if command -v raspi-config >/dev/null; then sudo raspi-config nonint do_spi 0; else echo "   no raspi-config: enable SPI by hand"; fi

echo "== 3/5 python environment in $VENV"
# --system-site-packages: so it can use the camera/GPIO packages apt just installed
[ -d "$VENV" ] || python3 -m venv --system-site-packages "$VENV"
"$VENV/bin/pip" install --upgrade pip
# keep the OS's numpy (the camera library is built against it)
NP=$(python3 -c 'import numpy; print(numpy.__version__)')
PINS="numpy==$NP"
# Pi 4: its CPU has no AES instructions, and MediaPipe builds newer than 0.10.18 crash without them
# ("This binary was compiled with AES enabled..."). 0.10.18 only exists for Python 3.11 / 3.12.
if [ "$(uname -m)" = aarch64 ] && ! grep -qw aes /proc/cpuinfo; then
  PY=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')
  case "$PY" in
    3.11|3.12) PINS="$PINS"$'\n'"mediapipe==0.10.18"; echo "   Pi 4 (no AES): using mediapipe 0.10.18" ;;
    *) echo "   Pi 4 + Python $PY: no MediaPipe build works on this combo."
       echo "   Reflash with Raspberry Pi OS (Legacy, 64-bit) (Python 3.11) and run this again."; exit 1 ;;
  esac
fi
"$VENV/bin/pip" install -r pi/requirements.txt -c <(echo "$PINS")

echo "== 4/5 models"
"$VENV/bin/python" pi/download_models.py

echo "== 5/5 start-on-boot service (installed, NOT turned on yet)"
sudo tee /etc/systemd/system/binjamin.service >/dev/null <<EOF
[Unit]
Description=Binjamin recycling buddy
After=network.target pigpiod.service
Wants=pigpiod.service

[Service]
User=$USER
WorkingDirectory=$REPO
Environment=PYTHONUNBUFFERED=1
ExecStart=$VENV/bin/python $REPO/pi/main.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload

cat <<EOF

done. next:
  source $VENV/bin/activate
  python pi/test_display.py      # then test_sensor.py, test_arms.py, test_camera.py, bench.py
  python pi/main.py --debug      # the real thing
  sudo systemctl enable --now binjamin    # when it all works: start on every boot
If SPI was just turned on, reboot first:  sudo reboot
EOF
