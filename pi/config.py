"""Binjamin (Raspberry Pi) settings. Everything you might tune at the bin lives here.

Left/right always means FROM THE VIEW OF A PERSON FACING BINJAMIN.
"""
import warnings
from pathlib import Path

# gpiozero suggests "pigpio" for steadier timing. The arms use it when it's running (SERVO_DRIVER below);
# everything else is fine without it, so hide that suggestion.
warnings.filterwarnings('ignore', message='.*pigpio pin factory.*')

ROOT = Path(__file__).resolve().parent.parent   # the repo
MODELS = ROOT / 'models'
FONTS = Path(__file__).resolve().parent / 'fonts'

# ---------------- the bins ----------------
MIDLINE = 0.5            # where the bins split in the camera's view (0 = left edge, 1 = right edge)

# Setup: every time he starts, he asks "where's recycling?" and you wave on that side for ~2 s.
SETUP_ON_START = True    # False = skip setup, use the side saved last time (or RECYCLE_SIDE below)
SETUP_HOLD_S = 2.0       # keep waving on one side this long to pick it
SETUP_TIMEOUT_S = 60     # nobody did setup in this long -> use the side saved last time
SETUP_DONE_S = 3.0       # how long he shows "RECYCLING <-" afterwards
SETUP_MIN_SIZE = 0.08    # hand size (fraction of the frame) that counts: ignores people far away
SETUP_DEADZONE = 0.08    # hands this close to MIDLINE don't count for either side
SIDE_FILE = Path(__file__).resolve().parent / 'recycle_side.txt'   # the side picked in setup (kept across restarts)
RECYCLE_SIDE = 'left'    # only used until the first setup: 'left' or 'right'

# ---------------- camera ----------------
CAMERA_SIZE = (640, 480)
CAMERA_FPS = 30
CAMERA_ROTATE_180 = True   # camera mounted upside down?
CAMERA_SWAP_RB = True      # Picamera2 hands over B,G,R. If camera_test.jpg (pi/test_camera.py) shows a red
                           # thing as blue, flip this
MIRROR = True              # camera faces the visitor (like a selfie cam): keep True

# ---------------- pins (BCM GPIO numbers) ----------------
PIN_ARM_LEFT = 13        # visitor's left arm (physical pin 33)  (swapped: matches how the housing is wired)
PIN_ARM_RIGHT = 12       # visitor's right arm (physical pin 32)
PIN_TRIG = 23            # US-100 Trig/TX (pin 16)
PIN_ECHO = 24            # US-100 Echo/RX (pin 18)
PIN_DISPLAY_DC = 25      # pin 22
PIN_DISPLAY_RST = 27     # pin 13
PIN_DISPLAY_BL = 22      # pin 15 (backlight); None if Lite/BL isn't wired
DISPLAY_SPI = (0, 0)     # SPI bus 0, CE0 (pin 24)

# ---------------- display (Adafruit 2.0" ST7789, 320x240) ----------------
DISPLAY_SIZE = (320, 240)   # landscape
DISPLAY_ROTATION = 270      # 90 or 270: flips the picture upside down if it's mounted the other way
DISPLAY_INVERT = True       # IPS panels need this. Colors look like a photo negative? set False
DISPLAY_BGR = False         # red and blue swapped? set True
DISPLAY_SPI_HZ = 24_000_000 # lower (e.g. 16_000_000) if the picture glitches on long wires

# ---------------- arms ----------------
# Each arm's positions, in degrees (-90..90; 0 = the servo's middle). Find the right numbers in the
# housing with:  python pi/test_arms.py --tune      (type an angle, the arm moves there)
#   down  = resting, arm hanging down        out = pointing sideways at the bin
#   up    = raised (happy)                   droop = a bit past down (sad)
#   wave  = the low end of the "not trash" wave (it swings between here and up)
# Arms swapped (left moves when it should be right)? swap PIN_ARM_LEFT / PIN_ARM_RIGHT above.
ARM_LEFT = {'down': 30, 'out': -60, 'up': -80, 'droop': 90, 'wave': -20}    # the visitor's left arm
ARM_RIGHT = {'down': -30, 'out': 60, 'up': 80, 'droop': -90, 'wave': 20}    # the visitor's right arm


def _pose(left, right):
    return (ARM_LEFT[left], ARM_RIGHT[right])


# Every pose is built from the positions above, so you only tune those 8 numbers.
POSES = {
    'idle':        _pose('down', 'down'),
    'point_left':  _pose('out', 'down'),    # item goes in the bin on the visitor's left
    'point_right': _pose('down', 'out'),
    'happy':       _pose('up', 'up'),       # both arms up
    'sad':         _pose('droop', 'droop'),
    'wave_a':      _pose('down', 'wave'),   # "not trash": right arm waves between wave and up
    'wave_b':      _pose('down', 'up'),
}
SERVO_DRIVER = 'pigpio'    # 'pigpio' = hardware-timed pulses, no jitter (needs: sudo systemctl enable --now pigpiod).
                           # Falls back to software pulses (can jitter) if pigpiod isn't running.
SERVO_SPEED = 150          # degrees per second: arms sweep to each pose instead of snapping (smaller current
                           # spikes on a weak 5 V supply). Lower = gentler/slower. None = snap (old behavior)
WAVE_MS = 450              # how fast the "not trash" wave flips (needs time to finish each swing at
                           # SERVO_SPEED: a 60 degree swing at 150 deg/s takes 0.4 s)
SERVO_PULSE = (0.001, 0.002)  # pulse width (s) for -90 and +90 degrees. Check your servos' spec
SERVO_RELAX_S = 0.8        # stop sending pulses this long after a move (no jitter/buzz while holding).
                           # Set None if the arms sag without power.

# ---------------- distance sensor (US-100, trigger/echo mode = jumper OFF) ----------------
WAKE_DISTANCE = 0.85       # meters: someone this close wakes him
SLEEP_DISTANCE = 1.10      # ...and he stays awake until they're further than this
SLEEP_DELAY = 8            # seconds with nobody near -> standby (camera + screen off)

# ---------------- models ----------------
HAND_MODEL = MODELS / 'hand_landmarker.task'
OBJECT_MODEL = MODELS / 'efficientdet_lite0.tflite'
TRASH_MODEL = MODELS / 'mobileclip_s0_vision.onnx'
TRASH_EMBEDDINGS = MODELS / 'trash-text-embeddings.json'  # shared with the web version (npm run labels)
TRASH_THREADS = 3          # CPU threads for the trash model (Pi 4 has 4; leave 1 for the camera + hands)
TRASH_LOGIT_SCALE = 100    # CLIP temperature (same as the web version)
MIN_CONFIDENCE = 0.6       # recycle / landfill: a bin's labels must add up to this, else confused -> landfill
NOTTRASH_MIN = 0.4         # lower bar for "not trash" (phone, Hydro Flask...): harmless if wrong

# ---------------- finding the item in the hand ----------------
OBJECT_ENABLED = True      # crop around the object found near the hand (off: crop around the hand)
OBJECT_MIN_SCORE = 0.2
OBJECT_SEARCH_SCALE = 5    # search a window this many hand-sizes wide
OBJECT_MIN_TOUCH = 0.2     # object box must overlap the hand this much
OBJECT_MAX_VS_HAND = 9
OBJECT_MIN_VS_HAND = 0.06
OBJECT_CROP_PADS = (1.3, 1.7)
OBJECT_HOLD_S = 0.7
OBJECT_IGNORE = ['person', 'chair', 'couch', 'bed', 'dining table', 'toilet', 'tv', 'bench', 'potted plant',
                 'refrigerator', 'oven', 'sink', 'car', 'bicycle', 'motorcycle', 'bus', 'truck', 'train',
                 'airplane', 'boat', 'traffic light', 'fire hydrant', 'stop sign', 'parking meter', 'bird',
                 'cat', 'dog', 'horse', 'sheep', 'cow', 'elephant', 'bear', 'zebra', 'giraffe']
HAND_CROP_SCALES = (2.4, 3.4)  # crop size around the hand when no object is found

# ---------------- which hands count (passersby are ignored) ----------------
HAND_MIN_CONFIDENCE = 0.7
HAND_MIN_SIZE = 0.14       # hand size as a fraction of the frame (bigger = must be closer)
HAND_STILL_RANGE = 0.06    # max wander over HAND_STILL_WINDOW
HAND_STILL_WINDOW = 0.5    # seconds
HAND_EDGE_MARGIN = 0.1     # ignore hands this close to the left/right edge
HAND_MAX_Y = 0.9           # ignore hands near the very bottom
HAND_GRACE = 0.2           # flickers shorter than this don't reset the hold timer

# ---------------- timing (seconds) ----------------
NOTICE_S = 0.4             # hand held up + still this long -> "noticed"
HOLD_S = 1.2               # ...this long -> "examining"
EXAMINE_S = 3.0            # the "hmmm" beat (Pi is slower than an iPad: room for ~3 trash model votes)
MIN_VOTES = 2              # trash model votes needed before deciding
LOST_HAND_S = 1.4          # hand gone this long while examining -> give up
NOTICED_TIMEOUT_S = 4.0
VERDICT_MIN_S = 0.7
EXIT_S = 0.5               # hand gone this long after a verdict = item was tossed
VERDICT_MAX_S = 9.0
REACTION_S = 2.8           # happy / sad / not-trash
IDLE_LINE_S = 7.0          # swap the idle message this often
CLEAR_S = 0.6              # after a reaction, the hand must be gone this long before he notices again
COMPLIANCE = True          # react to where the item went (happy / sad)
WATCHDOG_S = 15            # main loop stuck this long (e.g. camera cable dropped out) -> exit, so the
                           # start-on-boot service restarts Binjamin and reconnects the camera
