"""
Pure-OpenCV head detector for the Intel NUC client (no Django ORM dependency).
Guards OpenCV 4 vs 5 API differences safely.
"""
import logging
import threading
import time
from collections import deque

import cv2
import numpy as np

logger = logging.getLogger('camera_api')


class StandaloneHeadDetector:
    """Lightweight HOG + Haar Cascade head/person detector."""

    def __init__(self):
        self.hog = None
        if hasattr(cv2, 'HOGDescriptor'):
            try:
                self.hog = cv2.HOGDescriptor()
                self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
            except Exception as exc:
                logger.warning(f"HOGDescriptor unavailable: {exc}")
                self.hog = None

        self.face_cascade = None
        self.profile_face_cascade = None
        self.upper_body_cascade = None
        if hasattr(cv2, 'CascadeClassifier') and hasattr(cv2, 'data'):
            try:
                hc = cv2.data.haarcascades
                self.face_cascade = cv2.CascadeClassifier(hc + 'haarcascade_frontalface_default.xml')
                self.profile_face_cascade = cv2.CascadeClassifier(hc + 'haarcascade_profileface.xml')
                self.upper_body_cascade = cv2.CascadeClassifier(hc + 'haarcascade_upperbody.xml')
            except Exception as exc:
                logger.warning(f"CascadeClassifier unavailable: {exc}")

        self.confidence_threshold = 0.3
        self.tracking_lock = threading.Lock()
        self.frame_counter = 0
        self.last_full_detections = []
        self.head_count_history = deque(maxlen=20)
        self.stable_head_count = 0

    def detect_heads(self, frame, track_movement=False):
        if frame is None:
            return 0, [], None, 0.0, {}

        orig_h, orig_w = frame.shape[:2]
        target_w = 640
        scale = target_w / max(orig_w, 1)
        p_frame = cv2.resize(frame, (target_w, max(1, int(orig_h * scale))))
        gray = cv2.cvtColor(p_frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)

        inv_scale = 1.0 / scale
        annotated_raw = frame.copy()

        with self.tracking_lock:
            self.frame_counter += 1
            should_run_heavy = (self.frame_counter % 4 == 0)
            if not should_run_heavy and self.last_full_detections:
                return self._finalize(self.stable_head_count, self.last_full_detections, annotated_raw, inv_scale)

        all_detections = []

        if self.hog is not None:
            try:
                boxes, weights = self.hog.detectMultiScale(p_frame, winStride=(8, 8), padding=(4, 4), scale=1.05)
                for (x, y, w, h), weight in zip(boxes, weights):
                    if weight > self.confidence_threshold:
                        all_detections.append({'bbox': (x, y, w, h), 'confidence': float(weight), 'type': 'person'})
            except Exception:
                pass

        try:
            if self.face_cascade is not None and not self.face_cascade.empty():
                for box in self.face_cascade.detectMultiScale(gray, 1.1, 4, minSize=(30, 30)):
                    if not any(self._boxes_overlap(box, d['bbox'], 0.5) for d in all_detections):
                        all_detections.append({'bbox': tuple(box), 'confidence': 0.8, 'type': 'head'})

            if self.profile_face_cascade is not None and not self.profile_face_cascade.empty():
                for box in self.profile_face_cascade.detectMultiScale(gray, 1.1, 4, minSize=(30, 30)):
                    if not any(self._boxes_overlap(box, d['bbox'], 0.5) for d in all_detections):
                        all_detections.append({'bbox': tuple(box), 'confidence': 0.7, 'type': 'head'})

            if self.upper_body_cascade is not None and not self.upper_body_cascade.empty():
                for box in self.upper_body_cascade.detectMultiScale(gray, 1.1, 3, minSize=(50, 50)):
                    if not any(self._boxes_overlap(box, d['bbox'], 0.3) for d in all_detections):
                        all_detections.append({'bbox': tuple(box), 'confidence': 0.6, 'type': 'head'})
        except Exception:
            pass

        with self.tracking_lock:
            self.head_count_history.append(len(all_detections))
            self.stable_head_count = int(np.median(list(self.head_count_history)))
            self.last_full_detections = all_detections
            avg_conf = (sum(d['confidence'] for d in all_detections) / len(all_detections)) if all_detections else 0.0
            return self._finalize(self.stable_head_count, all_detections, annotated_raw, inv_scale, avg_conf)

    def _finalize(self, count, detections, frame, inv_scale, avg_conf=0.0):
        h, w = frame.shape[:2]
        for d in detections:
            x, y, bw, bh = [int(v * inv_scale) for v in d['bbox']]
            color = (0, 255, 0)
            cv2.rectangle(frame, (x, y), (x + bw, y + bh), color, 2)
            cv2.putText(frame, f"{d['type']} {int(d['confidence'] * 100)}%", (x, max(15, y - 10)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, 70), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, frame)
        cv2.putText(frame, f"EDU-MI AI HEADCOUNT: {count}", (20, 45), cv2.FONT_HERSHEY_DUPLEX, 1.0, (0, 255, 0), 2)
        cv2.putText(frame, time.strftime("%Y-%m-%d %H:%M:%S"), (max(20, w - 280), 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        return count, detections, frame, avg_conf, {}

    @staticmethod
    def _calculate_iou(b1, b2):
        x1, y1, w1, h1 = b1
        x2, y2, w2, h2 = b2
        xi1, yi1 = max(x1, x2), max(y1, y2)
        xi2, yi2 = min(x1 + w1, x2 + w2), min(y1 + h1, y2 + h2)
        if xi2 <= xi1 or yi2 <= yi1:
            return 0.0
        inter = (xi2 - xi1) * (yi2 - yi1)
        union = w1 * h1 + w2 * h2 - inter
        return inter / union if union > 0 else 0.0

    @staticmethod
    def _calculate_inclusion(small_box, large_box):
        sx, sy, sw, sh = small_box
        lx, ly, lw, lh = large_box
        xi1, yi1 = max(sx, lx), max(sy, ly)
        xi2, yi2 = min(sx + sw, lx + lw), min(sy + sh, ly + lh)
        if xi2 <= xi1 or yi2 <= yi1:
            return 0.0
        s_area = sw * sh
        return ((xi2 - xi1) * (yi2 - yi1)) / s_area if s_area > 0 else 0.0

    def _boxes_overlap(self, b1, b2, threshold=0.4):
        if self._calculate_iou(b1, b2) > threshold:
            return True
        return self._calculate_inclusion(b1, b2) > 0.8 or self._calculate_inclusion(b2, b1) > 0.8
