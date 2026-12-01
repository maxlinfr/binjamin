"""The trash model: MobileCLIP's image half (ONNX Runtime) + the shared trash list.

Same math as the web version (js/clip.js + js/bins.js), so both make the same calls:
crop -> image embedding -> compare with every trash description -> softmax -> add up per label -> per bin.
The text half was run ahead of time by `npm run labels` (models/trash-text-embeddings.json).
"""
import json
import time

import numpy as np

import config as C


class TrashModel:
    def __init__(self):
        import onnxruntime as ort
        data = json.loads(C.TRASH_EMBEDDINGS.read_text(encoding='utf-8'))
        self.labels = data['labels']
        rows, self.row_label = [], []
        for li, label in enumerate(self.labels):
            for ph in label['phrases']:
                rows.append(ph['embedding'])
                self.row_label.append(li)
        self.text = np.asarray(rows, dtype=np.float32)          # (phrases, 512), already normalized
        self.row_label = np.asarray(self.row_label)

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = C.TRASH_THREADS
        self.session = ort.InferenceSession(str(C.TRASH_MODEL), opts, providers=['CPUExecutionProvider'])
        self.input = self.session.get_inputs()[0].name
        self.output = next((o.name for o in self.session.get_outputs() if 'image_embeds' in o.name),
                           self.session.get_outputs()[0].name)
        self.ms = 0.0

    def classify(self, crop_rgb):
        """crop_rgb: (256, 256, 3) uint8 RGB -> [{'id', 'bin', 'item', 'p'}] for every label (p sums to 1)."""
        t0 = time.perf_counter()
        x = crop_rgb.astype(np.float32) / 255.0                 # MobileCLIP: rescale only, no mean/std
        x = np.ascontiguousarray(x.transpose(2, 0, 1)[None])    # (1, 3, 256, 256)
        v = self.session.run([self.output], {self.input: x})[0][0]
        v = v / (np.linalg.norm(v) + 1e-12)
        logits = C.TRASH_LOGIT_SCALE * (self.text @ v)
        e = np.exp(logits - logits.max())
        p = e / e.sum()
        per_label = np.bincount(self.row_label, weights=p, minlength=len(self.labels))
        self.ms = 0.8 * self.ms + 0.2 * (time.perf_counter() - t0) * 1000 if self.ms else (time.perf_counter() - t0) * 1000
        return [{'id': l['id'], 'bin': l['bin'], 'item': l['item'], 'p': float(per_label[i])}
                for i, l in enumerate(self.labels)]


class Ballot:
    """Collects the trash model's opinions over the examining beat, then makes the call (= js/bins.js)."""

    def __init__(self):
        self.frames = 0
        self.sums = {}  # label id -> [bin, item, summed p]

    def add(self, res):
        if not res:
            return
        self.frames += 1
        for c in res:
            slot = self.sums.setdefault(c['id'], [c['bin'], c['item'], 0.0])
            slot[2] += c['p']

    def top(self, n=5):
        f = max(1, self.frames)
        rows = [{'bin': b, 'item': it, 'p': s / f} for b, it, s in self.sums.values()]
        return sorted(rows, key=lambda r: -r['p'])[:n]

    def decide(self):
        """recycle/landfill need MIN_CONFIDENCE, nottrash only NOTTRASH_MIN, else confused (-> landfill)."""
        rows = self.top(999)
        bins = {}
        for r in rows:
            bins[r['bin']] = bins.get(r['bin'], 0) + r['p']
        best_bin, p = max(bins.items(), key=lambda kv: kv[1]) if bins else ('nothing', 0.0)
        need = C.NOTTRASH_MIN if best_bin == 'nottrash' else C.MIN_CONFIDENCE
        guess = next((r['item'] for r in rows if r['bin'] != 'nothing'), None)
        if best_bin != 'nothing' and p >= need:
            item = next(r['item'] for r in rows if r['bin'] == best_bin)
            return {'bin': best_bin, 'item': item, 'conf': p, 'frames': self.frames}
        return {'bin': 'confused', 'item': None, 'guess': guess, 'conf': p, 'frames': self.frames}
