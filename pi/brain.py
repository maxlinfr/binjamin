"""Binjamin's brain: the state machine (port of js/brain.js, minus the face model).

  standby ──someone near──▶ idle ──hand held still──▶ noticed ──still held──▶ examining ──~3 s──▶ recycle | landfill | confused | nottrash
                                                                                                    │
                            happy ◀── hand left on the correct side ───────────────────────────────┤
                            sad   ◀── hand left on the wrong side   ───────────────────────────────┘

The distance sensor replaces the stare: it decides whether anyone is there at all (standby vs awake).
Low confidence is a feature: "confused" points at landfill.
"""
import config as C
from trash import Ballot

STATES = ['idle', 'noticed', 'examining', 'recycle', 'landfill', 'confused', 'happy', 'sad', 'nottrash', 'loading', 'standby']
EXAMINE_INTERVAL = 0.14  # try a new sample this often (the trash model's speed is the real limit)


def other_side(s):
    return 'right' if s == 'left' else 'left'


def side_of_bin(b):
    return C.RECYCLE_SIDE if b == 'recycle' else other_side(C.RECYCLE_SIDE)


def clamp(v, a, b):
    return max(a, min(b, v))


class Brain:
    def __init__(self, classify):
        """classify(sample_index) -> concurrent.futures.Future of trash model results, or None."""
        self.classify = classify
        self.state = 'loading'
        self.info = {}
        self.line = None         # which message set to show ('lost', 'bye', 'nudge'...), None = the state's own
        self.version = 0         # bumps on every change: the screen + arms redraw when it does
        self.entered = 0.0
        self.hand = None
        self.hand_last = -1e9
        self.hand_track = []     # (t, x, y) in user coords
        self.need_clear = False
        self.clear_since = 0.0
        self.presented_since = 0.0
        self.last_presented = -1e9
        self.held = 0.0
        self.quality = {'ok': False}
        self.ballot = Ballot()
        self.exam_id = 0
        self.pending = None      # sample in flight: (exam_id, future)
        self.last_sample = 0.0
        self.sample_n = 0
        self.nudged = False
        self.last_decision = None
        self.last_exit = None

    def go(self, state, info=None, now=0.0, line=None):
        self.state, self.info, self.entered, self.line = state, info or {}, now, line
        if state == 'noticed':
            self.nudged = False
        self.version += 1

    def say(self, line):
        self.line = line
        self.version += 1

    def force(self, state, now=0.0):
        """Show a state by hand (test screens / keyboard in --mock)."""
        demo = {
            'recycle': {'item': 'plastic bottle', 'target_bin': 'recycle', 'target_side': side_of_bin('recycle')},
            'landfill': {'item': 'coffee cup', 'target_bin': 'landfill', 'target_side': side_of_bin('landfill')},
            'confused': {'guess': 'mystery blob', 'target_bin': 'landfill', 'target_side': side_of_bin('landfill')},
            'happy': {'item': 'plastic bottle'}, 'sad': {'item': 'plastic bottle'}, 'nottrash': {'item': 'phone'},
        }.get(state, {})
        self.go(state, demo, now)

    def standby(self, now):
        self.hand, self.hand_track, self.need_clear, self.pending = None, [], False, None
        self.go('standby', {}, now)

    # ---------- every camera frame ----------
    def tick(self, now, hand, present=True):
        """hand: None or {'x', 'y', 'size'} in user coords (0-1). present: someone near the distance sensor."""
        self.hand = hand
        if hand:
            self.hand_last = now
            self.hand_track.append((now, hand['x'], hand['y']))
        while self.hand_track and now - self.hand_track[0][0] > 2.5:
            self.hand_track.pop(0)

        if self.need_clear:
            if hand:
                self.clear_since = 0.0
            else:
                self.clear_since = self.clear_since or now
                if now - self.clear_since > C.CLEAR_S:
                    self.need_clear = False

        # Is a hand being *presented* (close, still, in the middle), not just passing by?
        q = self.hand_quality(now)
        self.quality = q
        if q['ok']:
            if now - self.last_presented > C.HAND_GRACE:
                self.presented_since = now  # a new hold begins
            self.last_presented = now
        presented = now - self.last_presented <= C.HAND_GRACE
        self.held = now - self.presented_since if presented else 0.0
        self._collect()

        age = now - self.entered
        s = self.state
        if s in ('loading', 'standby'):
            return

        if s == 'idle':
            if self.need_clear:
                return
            if self.held > C.NOTICE_S:
                self.go('noticed', {}, now)
            elif age > C.IDLE_LINE_S:
                self.go('idle', {}, now)  # fidget: new message

        elif s == 'noticed':
            if self.held > C.HOLD_S:
                self.start_exam(now)
                return
            if present and not hand and not self.nudged and age > 3.5:
                self.nudged = True
                self.say('nudge')
            hand_gone = not hand and now - self.hand_last > C.NOTICED_TIMEOUT_S and age > C.NOTICED_TIMEOUT_S
            if hand_gone and (not present or age > 15):
                self.go('idle', {}, now, line='bye')

        elif s == 'examining':
            if not hand and now - self.hand_last > C.LOST_HAND_S:
                self.go('idle', {}, now, line='lost')
                return
            # only still frames vote: no motion blur, and a passing hand can't sneak in
            if not self.pending and hand and q.get('still') and now - self.last_sample >= EXAMINE_INTERVAL:
                self.last_sample = now
                fut = self.classify(self.sample_n)
                self.sample_n += 1
                if fut is not None:
                    self.pending = (self.exam_id, fut)
            enough = self.ballot.frames >= C.MIN_VOTES
            if (age >= C.EXAMINE_S and enough) or age >= C.EXAMINE_S * 3:
                self.decide(now)

        elif s in ('recycle', 'landfill', 'confused'):
            if not C.COMPLIANCE:
                if age > C.VERDICT_MAX_S / 2:
                    self.go('idle', {}, now, line='bye')
                return
            if age > C.VERDICT_MIN_S and not hand and now - self.hand_last > C.EXIT_S:
                ex = self.exit_side()
                self.last_exit = ex
                self.need_clear = True
                if ex:
                    correct = ex['side'] == self.info.get('target_side')
                    self.go('happy' if correct else 'sad', {**self.info, 'went_side': ex['side']}, now)
                else:
                    self.go('idle', {}, now, line='bye')
            elif age > C.VERDICT_MAX_S:
                self.need_clear = True
                self.go('idle', {}, now, line='bye')

        elif s in ('happy', 'sad', 'nottrash'):
            if age > C.REACTION_S:
                self.need_clear = True
                self.go('idle', {}, now)

    def _collect(self):
        """Pick up a finished trash model sample (it runs in a background thread)."""
        if not self.pending or not self.pending[1].done():
            return
        exam, fut = self.pending
        self.pending = None
        try:
            res = fut.result()
        except Exception as e:  # noqa: BLE001 - a failed sample just doesn't vote
            print('[trash] sample failed:', e, flush=True)
            return
        if res and exam == self.exam_id and self.state == 'examining':
            self.ballot.add(res)

    def hand_quality(self, now):
        """Close enough + still enough + not at the edges = someone is showing me something."""
        h = self.hand
        if not h:
            return {'ok': False}
        pts = [(x, y) for t, x, y in self.hand_track if now - t <= C.HAND_STILL_WINDOW]
        rng = max(max(p[0] for p in pts) - min(p[0] for p in pts), max(p[1] for p in pts) - min(p[1] for p in pts)) if pts else 0.0
        big = h['size'] >= C.HAND_MIN_SIZE
        still = rng <= C.HAND_STILL_RANGE
        in_zone = C.HAND_EDGE_MARGIN <= h['x'] <= 1 - C.HAND_EDGE_MARGIN and h['y'] <= C.HAND_MAX_Y
        return {'ok': big and still and in_zone, 'size': h['size'], 'range': rng, 'big': big, 'still': still, 'in_zone': in_zone}

    def start_exam(self, now):
        self.exam_id += 1
        self.pending = None
        self.ballot = Ballot()
        self.last_sample = 0.0
        self.sample_n = 0
        self.go('examining', {}, now)

    def decide(self, now):
        d = self.ballot.decide()
        d['top'] = self.ballot.top(3)
        self.last_decision = d
        if d['bin'] == 'nottrash':
            self.go('nottrash', d, now)
            return
        target_bin = 'recycle' if d['bin'] == 'recycle' else 'landfill'
        self.go(d['bin'], {**d, 'target_bin': target_bin, 'target_side': side_of_bin(target_bin)}, now)

    def exit_side(self):
        """Where did the item go? The hand's last position, nudged by which way it was moving as it left."""
        hl = self.hand_last
        pts = [(t, x) for t, x, y in self.hand_track if t > hl - 0.4 and t >= self.entered - 1.5]
        if not pts:
            return None
        (ta, xa), (tb, xb) = pts[0], pts[-1]
        vx = (xb - xa) / max(1e-3, tb - ta)
        x = xb + clamp(vx * 0.25, -0.25, 0.25)
        return {'side': 'left' if x < C.MIDLINE else 'right', 'x': x}
