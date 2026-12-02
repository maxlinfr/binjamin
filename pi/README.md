# Binjamin on a Raspberry Pi 4

This folder is the Raspberry Pi version of Binjamin: one Python program that runs the camera, the models, the arms, the distance sensor and the screen. **The web version (the rest of the repo) is untouched** and still runs on an iPad or laptop as before.

> Status: code written and tested on a laptop (`--mock`, real models, faked hardware). **Not yet run on the Pi itself**: section 4 tests each part there.

## What changed from the Pi 5 guide

| Pi 5 guide (`arduino code/binjamin-direct-files`) | This build |
|---|---|
| Raspberry Pi 5 | **Raspberry Pi 4, 4 GB** |
| Browser (Chromium) runs the models; a Python server streams camera frames to it | **One Python program, no browser.** Faster on a Pi 4 and nothing to stream |
| 4 servos: 2 arms + 2 eyebrows | **2 servos: arms only** (the housing has no room for eyebrows) |
| Face model wakes him when someone stares | **Distance sensor wakes him** (someone within ~85 cm). Face model removed, which frees a lot of CPU |
| No screen | **Adafruit 2.0" ST7789 colour screen (320×240, SPI)** shows his messages: "RECYCLE →", "hmmm…", "bro." |
| Tap-through setup screen in the browser | **Wave setup on every start**: the screen asks "where's recycling?", you wave on that side for 2 s |
| Desktop + browser autostart | **Starts on boot as a system service**; no desktop needed |

Kept from the colleague's files: the distance sensor wiring and wake/sleep logic (`WAKE_DISTANCE`, `SLEEP_DISTANCE`, `SLEEP_DELAY`), the servo pins for the arms and the power wiring. Not used: `server.py`, `js/main.js`, `js/pi.js`, `sw.js` (they would overwrite the newer web code; don't copy them into the repo).

## How it works

```text
nobody near ── distance sensor: someone within 85 cm ──▶ awake: camera on, screen "show me some trash"
   ▲                                                          │ hand held still ~1 s
   │                                                          ▼
   └── nobody for 8 s ◀── arms react ◀── hand leaves ◀── arm points at the right bin ◀── "hmmm…" (trash model)
       (camera off,       happy: right bin              screen: "RECYCLE →" + item
        screen off)       sad: wrong bin
```

1. **Distance sensor**: wakes him when someone is close, puts him to sleep 8 s after they leave.
2. **Hand tracker** (MediaPipe): waits for a hand held still in front of him; passing hands are ignored.
3. **Object finder** (MediaPipe): uses the hand as a waypoint and crops the item itself, not the hand.
4. **Trash model** (MobileCLIP): picks the item from the trash list in `js/trash-labels.js`, shared with the web version. Uncertain → landfill.
5. **Arms + screen**: point at the bin, show the message, then react to where the hand went.

## 1. Parts

- Raspberry Pi 4 (4 GB) + **official 5.1 V 3 A USB-C supply**
- microSD card (16 GB+) with **Raspberry Pi OS 64-bit**
- **Camera Module 3** + the standard 15-pin ribbon cable that comes with it (the 22-pin cable in the Pi 5 guide is Pi 5 only)
- **Adafruit 2.0" 320×240 ST7789 display** (SPI breakout)
- **2 servos** (arms), 5 V
- **US-100 ultrasonic distance sensor** (Adafruit "3V or 5V logic" version; pins VCC, Trig/TX, Echo/RX, GND, GND)
- **External regulated 5 V supply** for the servos (5 V 3 A is plenty for two small servos; check your servos' stall current)
- Perfboard, 2 three-pin servo headers, screw terminal, **470–1000 µF capacitor** (≥10 V) across the servo rail, jumper wires

## 2. Wiring

### Already wired to the Pi 5 guide?

Keep it. The arms (GPIO 12, 13), distance sensor (GPIO 23, 24) and power rails use the same pins here. Only:
1. **Unplug the eyebrow servos** (GPIO 18, 19 / physical pins 12, 35).
2. **Add the display** (below). If it's already wired from Adafruit's tutorial, **move RST off GPIO 24** (that's ECHO) to GPIO 27 / pin 13.
3. Confirm the external 5 V rail only shares **ground** with the Pi.
4. **Distance sensor:** if it's on the 5 V rail *with* the ECHO divider, that works, leave it. The simpler option is below (3.3 V, no divider). Never combine 3.3 V power with the divider. Either way, **take the jumper off the back of the US-100** (see below).

A Pi 5 power supply also works on a Pi 4, and Camera Module 3's normal cable fits the Pi 4's camera port.

### Pin map

| Part | Wire | Pi GPIO | Physical pin |
|---|---|---:|---:|
| **Display** | VIN | 3.3 V | 1 |
| | GND | GND | 20 |
| | SCK (CK) | GPIO 11 | 23 |
| | MOSI (SI) | GPIO 10 | 19 |
| | TFT CS (TC) | GPIO 8 | 24 |
| | DC | GPIO 25 | 22 |
| | RST (RT) | **GPIO 27** | 13 |
| | Backlight (BL / Lite) | GPIO 22 | 15 |
| | MISO (SO), SD CS (CC) | not connected | — |
| **Left arm servo** (visitor's left) | signal | GPIO 12 | 32 |
| **Right arm servo** | signal | GPIO 13 | 33 |
| **Distance sensor (US-100)** | VCC | 3.3 V | 17 |
| | Trig/TX | GPIO 23 | 16 |
| | Echo/RX | GPIO 24 (direct, no resistors) | 18 |
| | GND | common ground | — |
| **Common ground** | perfboard ground rail | GND | 14 |
| **Camera** | ribbon cable | CSI "CAMERA" port | — |

Labels in brackets are the short names printed on some Adafruit boards. **Do not use GPIO 24 for the display's RST** even though Adafruit's example code does: GPIO 24 is the distance sensor's ECHO.

The old eyebrow pins (GPIO 18, 19) are now free.

**US-100 jumper:** the small jumper on the back picks the mode. **Jumper off = trigger/echo mode**, which is what this code uses. Jumper on = serial mode, which won't respond to trigger pulses (the sensor test will just time out). Powered from 3.3 V, the US-100's signals are 3.3 V, so ECHO connects straight to the Pi.

### Power

```text
Pi USB-C supply ──▶ Raspberry Pi 4 (its own power, nothing else)
                        │
                        ├── 3.3 V (pin 1)  ──▶ display VIN       (small parts: Pi power is fine)
                        ├── 3.3 V (pin 17) ──▶ US-100 VCC
                        └── GND (pin 14) ───┐
                                            │
External 5 V supply                         │
  +5 V ──┬──────────┐                       │
         │          │                       │
     left arm   right arm                   │
       V+          V+                       │
  GND ───┴──────────┴───────────────────────┴── common ground rail
                                                 (servo GNDs, US-100 GND, display GND, supply −, Pi GND)

  470–1000 µF capacitor across +5 V and GND, close to the servo headers

Pi GPIO 12 ─────────────── left arm signal
Pi GPIO 13 ─────────────── right arm signal
Pi GPIO 23 ─────────────── US-100 Trig/TX
Pi GPIO 24 ─────────────── US-100 Echo/RX      (3.3 V signal: no divider)
```

Rules that keep the Pi alive:
- **Never connect the external 5 V to the Pi's 5 V or 3.3 V pins.** Only the grounds are joined.
- **Nothing above 3.3 V into a GPIO pin.** That's why the US-100 runs on 3.3 V here. (If you power it from 5 V instead, its ECHO is 5 V and needs a 1 kΩ / 1.8 kΩ divider.)
- Servos never get power from the Pi.
- Route the servos' ground straight to the supply's ground, not through the Pi.
- Wire everything with power off. Check for shorts and measure the 5 V rail before plugging in servos.

### Arm poses

Each arm has four positions in `pi/config.py`, in degrees (−90 to 90, where 0 is the servo's middle). Every pose is built from them:

```python
ARM_LEFT  = {'down': 30,  'out': -60, 'up': -80, 'droop': 90,  'wave': -20}  # visitor's left arm
ARM_RIGHT = {'down': -30, 'out': 60,  'up': 80,  'droop': -90, 'wave': 20}   # visitor's right arm
```

| When | Pose |
|---|---|
| idle / asleep | both `down` |
| item goes in the bin on the visitor's left | left arm `out` |
| item goes in the bin on the visitor's right | right arm `out` |
| confused | points at landfill (same as above) |
| right bin (happy) | both `up` |
| wrong bin (sad) | both `droop` |
| not trash | right arm waves between `wave` and `up` |

Arms sweep to each pose at `SERVO_SPEED` (150°/s) instead of snapping, which keeps current spikes small on a weak 5 V supply.

**Calibrating in the housing:**
1. `python pi/test_arms.py --tune`. Type `L 0` / `R 0` and Enter to put both servos in the middle. If an arm doesn't hang down there, either re-seat the arm on the servo's spline so it does, or note the angle where it does (that's its `down`).
2. For each arm, type angles (`L -45`, `R 60`, or `L+` / `L-` to nudge by 5°) until it points sideways at its bin: that's `out`. Then find `up` and `droop` the same way. If the arms can't reach a position without straining, pick a smaller angle.
3. **The wrong arm moves when you type `L`?** In `pi/config.py`, swap the numbers of `PIN_ARM_LEFT` and `PIN_ARM_RIGHT` (or swap the two signal wires).
4. Put the 8 numbers into `ARM_LEFT` / `ARM_RIGHT`, then check with `python pi/test_arms.py` (runs through every pose). `q` quits tuning; the arms go back to `down`.

## 3. Set up the Pi

### Check the OS

Boot the Pi with a monitor (micro-HDMI) and keyboard, open a terminal:

```bash
cat /etc/os-release     # which Raspberry Pi OS
uname -m                # must say aarch64 (64-bit)
python3 --version       # Pi 4: must be 3.11 or 3.12
```

**Why the Python version matters on a Pi 4:** its processor lacks the AES instructions that MediaPipe's newest builds need, so a Pi 4 has to use MediaPipe 0.10.18, which only exists for Python 3.11 and 3.12. (A Pi 5 can use any version.)

If it says `armv7l` (32-bit), won't boot, or Python is 3.13 or newer: reflash the card with **Raspberry Pi Imager** → Raspberry Pi 4 → **Raspberry Pi OS (Legacy, 64-bit)** (Python 3.11). Set the username, Wi-Fi and SSH in Imager's settings before writing. Reflashing erases the card.

### Turn on the camera and SPI

```bash
sudo raspi-config nonint do_spi 0      # 0 = enable SPI (for the display)
sudo reboot
```

The camera needs no setting on current Raspberry Pi OS. Test it (power off before plugging in the ribbon cable):

```bash
rpicam-hello --list-cameras            # should list imx708 (Camera Module 3)
rpicam-still -n -o ~/test.jpg
```

### Install Binjamin

Get the code onto the Pi with `git clone` (copying the folder over from Windows can break the `.sh` scripts' line endings):

```bash
cd ~
git clone https://github.com/maxlinfr/binjamin.git
cd binjamin
bash pi/install.sh
sudo reboot              # once, so SPI turns on
```

`install.sh` installs the system packages (camera, GPIO, SPI), makes a Python environment in `~/binjamin-venv`, installs MediaPipe + ONNX Runtime, downloads the models into `models/` (about 60 MB, needs internet once) and installs the start-on-boot service without turning it on. After that it runs offline.

## 4. Test each part on its own

Every time you open a new terminal: `cd ~/binjamin && source ~/binjamin-venv/bin/activate`. Then:

| Test | Command | Should | If not |
|---|---|---|---|
| Screen | `python pi/test_display.py` | color bars (red, green, blue, left to right) with "TOP LEFT" in the top-left corner, then every message screen | upside down → `DISPLAY_ROTATION = 270`; red and blue swapped → `DISPLAY_BGR = True`; looks like a negative → `DISPLAY_INVERT = False`; black → section 8 |
| Distance sensor | `python pi/test_sensor.py` | distance about 5× a second; "AWAKE" within 85 cm, "standby" 8 s after you leave | stuck at 2.00 m → US-100 jumper still on, or Trig/Echo swapped |
| Arms | `python pi/test_arms.py` | each pose for 2 s, then a wave (**horns off the first time**) | wrong arm → swap `PIN_ARM_LEFT` / `PIN_ARM_RIGHT`; wrong direction or angle → `python pi/test_arms.py --tune` (see Arm poses) |
| Tune the arms | `python pi/test_arms.py --tune` | type `L 30` / `R -45`, the arm moves there | see Arm poses in section 2 |
| Camera + hand | `python pi/test_camera.py` | saves `camera_test.jpg`, then prints fps and "hand: yes" when you hold a hand up ~50 cm away | **open `camera_test.jpg`**: red things look blue → `CAMERA_SWAP_RB = False`; upside down → `CAMERA_ROTATE_180 = True` |
| Speed | `python pi/bench.py` | times the hand tracker, object finder and trash model, and how many votes fit in the "hmmm" | under 2 votes → raise `EXAMINE_S` |

All settings are in `pi/config.py`. Restart the program after changing it.

## 5. Run it

```bash
python pi/main.py            # the real thing
python pi/main.py --debug    # also prints, every second: fps, distance, hand checks, model speeds, votes
```

It prints every state change, and every verdict with what the trash model saw, e.g.
`-> recycle soda bottle | conf 0.97, 5 votes | saw: soda bottle 0.95, plastic bottle 0.03`.
Ctrl+C stops it and puts the arms back to idle.

### Setup: which bin is recycling

Every time Binjamin starts (power on, or the service restarting), the screen asks **"where's recycling?"**:

1. Stand in front of him and **wave (or hold) your hand on the recycling bin's side**, as seen by you, facing him. About an arm's length away.
2. An arrow and a progress bar show which side he sees. Keep going for 2 s.
3. He shows **"RECYCLING ←"**, points at it, and saves it. Then he's ready.

No wifi or laptop needed. If nobody does setup within 60 s, he keeps the side from last time ("nobody told me, so same as last time"). The side is saved in `pi/recycle_side.txt`.

- To redo setup: restart him (power off and on, or `sudo systemctl restart binjamin`).
- To skip it: `SETUP_ON_START = False` in `pi/config.py`, or `python pi/main.py --no-setup`.
- Not picking up your hand? In `--debug` the setup line shows `hand at x 0.62 (left < 0.42, right > 0.58)`: hands in the middle don't count, so move it further to the side.

Set `MIDLINE` (0–1, default 0.5) if the gap between the bins isn't in the middle of the camera's view.

### On a laptop first (no Pi hardware)

`--mock` uses the laptop's webcam, shows the screen in a window (plus a camera window with the hand box and the midline), prints the arm poses, and pretends someone is always standing there. Windows PowerShell, from the repo folder (the environment goes in your home folder, outside OneDrive):

```powershell
python -m venv $HOME\binjamin-venv
& $HOME\binjamin-venv\Scripts\python -m pip install -r pi\requirements.txt
& $HOME\binjamin-venv\Scripts\python pi\download_models.py
& $HOME\binjamin-venv\Scripts\python pi\main.py --mock --debug
```

Keys (click a Binjamin window first): **P** someone there / nobody, **F** flip the recycle side, **S** setup again, **1–9** show a state (1 idle … 9 not trash), **A** back to automatic, **Q** quit. `python pi\test_display.py --mock` shows every screen.

## 6. Tune

Everything lives in `pi/config.py`:
- **Wake distance:** `WAKE_DISTANCE` (0.85 m), `SLEEP_DISTANCE` (1.10 m), `SLEEP_DELAY` (8 s). Two distances so he doesn't flicker on and off at the edge.
- **Arm poses:** `ARM_LEFT` / `ARM_RIGHT`, found with `python pi/test_arms.py --tune` (see Arm poses). `SERVO_RELAX_S` stops the servo pulses 0.8 s after each move (no buzzing or jitter while holding still); set it to `None` if the arms sag without power.
- **Hand checks:** `HAND_MIN_SIZE` (how close), `HAND_STILL_RANGE` (how still), `HAND_EDGE_MARGIN`. Passersby are ignored. In `--debug`, a `!` marks the hand check that's failing.
- **The "hmmm" beat:** `EXAMINE_S` (3 s) and `MIN_VOTES` (2). Check with `bench.py`.
- **Trash model confidence:** `MIN_CONFIDENCE` (0.6 for recycle/landfill) and `NOTTRASH_MIN` (0.4 for "not trash"), same as the web version.
- **Finding the item:** `OBJECT_MIN_SCORE`. The `--debug` "crop:" part shows whether he cropped the item ("on bottle 0.45") or fell back to the hand.
- **Messages:** `pi/messages.py` has every line on the screen, plus the colors.

To change which items the trash model knows, edit `js/trash-labels.js` and rebuild on a laptop with `npm run labels` (see the main README). Both versions pick it up.

## 7. Start on boot

```bash
sudo systemctl enable --now binjamin    # start now and on every boot
journalctl -u binjamin -f               # watch its output
sudo systemctl restart binjamin         # after changing pi/config.py
sudo systemctl disable --now binjamin   # stop autostarting (e.g. while testing by hand)
```

Stop the service before running `pi/main.py` or a test by hand: only one program can use the camera and the pins at a time. No desktop or monitor is needed once this works.

## 8. Troubleshooting

| Problem | Check |
|---|---|
| Screen stays black | SPI on (`ls /dev/spidev*` shows files), wiring vs pin map, backlight pin |
| Screen shows garbage or flickers | lower `DISPLAY_SPI_HZ` (long jumper wires), check the wiring |
| `Permission denied` on SPI / GPIO / camera | your user must be in the `spi`, `gpio`, `video` groups (the default Pi user is) |
| Install fails on `mediapipe` | `uname -m` must say `aarch64` (64-bit OS) |
| `This binary was compiled with AES enabled, but…` | Pi 4 with a too-new MediaPipe. `source ~/binjamin-venv/bin/activate && pip install "mediapipe==0.10.18" "numpy<2"` (`install.sh` now does this automatically on a Pi 4) |
| Camera "busy", or a test fails while the service runs | `sudo systemctl stop binjamin` first |
| Never wakes | `python pi/test_sensor.py`; timeouts = US-100 jumper still on, or wiring; nearby walls or the bin itself inside 85 cm |
| Always awake | something permanently within `WAKE_DISTANCE`; lower it or angle the sensor |
| Distance jumps when arms move | capacitor on the 5 V rail, keep sensor wires away from servo wires |
| Servo jitter | 5 V rail sagging under load, shared ground; if still jittery, switch to the Pi's hardware PWM (GPIO 12/13 support it) |
| Pi reboots / lightning-bolt icon | Pi's own supply too weak, or the 5 V rails touching |
| Camera not found | ribbon cable orientation, `rpicam-hello --list-cameras`, nothing else using the camera |
| Points at the wrong bin | redo setup (restart him) and wave on the recycling side; check `MIRROR = True` |
| Slow "hmmm…" | `python pi/bench.py`; the trash model is the slow part; raise `EXAMINE_S` |

## 9. Known limits

- **Not yet run on a Pi.** On a laptop: hand tracker 11 ms, object finder 40 ms, trash model 23 ms per frame. A Pi 4 will be several times slower; `bench.py` tells you how much.
- The screen driver is written for this display but only tested against fake hardware. If the picture is wrong, the settings in section 4 fix orientation and colors.
- Where the item went is guessed from where the hand left the frame. There's no sensor in the bins.
- A group of people can still confuse the hand tracker. The distance sensor helps (only people close by count), but locking onto one person's hand is a planned improvement.
- The trash model only knows what's on the list; paper is its weakest category.

## 10. Two-day plan

| | Software | Hardware |
|---|---|---|
| **Day 1** | ~~write `pi/`, test it on a laptop~~ done | check the OS (section 3), install, run every test in section 4 |
| **Day 2** | install on the Pi, run the tests in section 4, check speed | mount in the housing, try the wave setup, tune poses and wake distance, turn on autostart |
