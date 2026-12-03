import os
import threading
import time

import cv2

FACE_CASCADE_FILENAME = "haarcascade_frontalface_default.xml"
EYE_CASCADE_FILENAME = "haarcascade_eye.xml"
MAX_PROCESS_WIDTH = 480
STALE_AFTER_SECONDS = 3.0


def init_video_stats() -> dict:
    """Return a clean video observation accumulator dictionary."""
    return {
        "frames": 0,
        "face_frames": 0,
        "centered_frames": 0,
        "posture_frames": 0,
        "brightness_total": 0.0,
        "invalid_frames": 0,
        "face_detection_available": None,
        "face_detection_error": None,
        "posture_available": None,
        "camera_facing_available": None,
        "camera_facing_error": None,
        "last_frame_at": None,
        "last_face_visible": None,
        "last_face_center_x_ratio": None,
        "last_face_center_y_ratio": None,
        "last_face_height_ratio": None,
        "last_framing_status": None,
        "last_framing_message": None,
        "last_posture_status": None,
        "last_posture_message": None,
        "last_camera_facing": None,
        "last_camera_facing_message": None,
        "last_error": None,
    }


def _cascade_path(cascade_filename: str = FACE_CASCADE_FILENAME) -> str:
    """Return the expected Haar cascade path, or an empty string if unavailable."""
    data_dir = getattr(getattr(cv2, "data", None), "haarcascades", "")
    if not data_dir:
        return ""
    return os.path.join(data_dir, cascade_filename)


def _initialize_cascade(cascade_filename: str, cascade_path=None):
    """Build a Haar cascade safely. Returns (detector, error) and never raises."""
    path = cascade_path if cascade_path is not None else _cascade_path(cascade_filename)
    if not path or not os.path.isfile(path):
        missing_path = path or "cv2.data.haarcascades is unavailable"
        return None, f"Haar cascade file not found: {missing_path}"

    classifier_class = getattr(cv2, "CascadeClassifier", None)
    if classifier_class is None:
        return None, "OpenCV CascadeClassifier API is unavailable."

    try:
        detector = classifier_class(path)
        if detector is None or detector.empty():
            return None, f"Haar cascade could not be loaded: {path}"
    except Exception as error:
        return None, f"Could not initialize Haar cascade detector: {error}"

    return detector, None


def _initialize_face_detector(cascade_path=None):
    """Build the Haar face detector without allowing setup failures to escape."""
    return _initialize_cascade(FACE_CASCADE_FILENAME, cascade_path)


def _initialize_eye_detector(cascade_path=None):
    """Build the optional Haar eye detector used for the rough facing estimate."""
    return _initialize_cascade(EYE_CASCADE_FILENAME, cascade_path)


def _resize_for_processing(image):
    """Downscale large camera frames before running detection."""
    height, width = image.shape[:2]
    if width <= MAX_PROCESS_WIDTH:
        return image

    scale = MAX_PROCESS_WIDTH / float(width)
    new_height = max(1, int(round(height * scale)))
    return cv2.resize(image, (MAX_PROCESS_WIDTH, new_height), interpolation=cv2.INTER_AREA)


def _framing_feedback(center_x_ratio: float, center_y_ratio: float):
    """Return a current framing status and message, not a perfection score."""
    if center_x_ratio < 0.35:
        return "move_right", "Move slightly right so your face is centered."
    if center_x_ratio > 0.65:
        return "move_left", "Move slightly left so your face is centered."
    if center_y_ratio < 0.25:
        return "move_down", "Move slightly down so your face is not near the top edge."
    if center_y_ratio > 0.75:
        return "move_up", "Move slightly up so your face is not near the bottom edge."
    return "good", "Good framing — your face is near the center."


def _face_size_feedback(height_ratio: float, vertical_ratio: float, centered: bool):
    """Return approximate face-box size and position feedback."""
    if height_ratio < 0.12:
        return "move_closer", "Move a little closer so your face appears larger in the frame."
    if height_ratio > 0.62:
        return "move_back", "Move back a little so your face fits more comfortably in the frame."
    if vertical_ratio < 0.18:
        return "move_down", "Move down a little or lower the camera so your face is not near the top edge."
    if vertical_ratio > 0.68:
        return "move_up", "Move up a little or raise the camera so your face is not near the bottom edge."
    if not centered:
        return "center", "Center your face in the frame."
    return "good", "Approximate face position and size look reasonable."


def _estimate_camera_facing(gray, face_box, eye_detector):
    """
    Give a conservative camera-facing estimate from detected eye regions.

    This is not facial-landmark-based head pose and is not eye-contact detection.
    It only indicates whether two eye regions appear roughly level and centered
    enough to suggest the face is oriented toward the camera.
    """
    x, y, w, h = face_box
    if w <= 0 or h <= 0:
        return None, "Camera-facing estimate unavailable for an empty face region."

    roi_gray = gray[y : y + h, x : x + w]
    if roi_gray.size == 0:
        return None, "Camera-facing estimate unavailable for an empty face region."

    upper_roi = roi_gray[: max(1, int(h * 0.62)), :]
    min_eye = (max(8, w // 10), max(8, h // 10))
    eyes = eye_detector.detectMultiScale(
        upper_roi,
        scaleFactor=1.1,
        minNeighbors=4,
        minSize=min_eye,
    )
    if eyes is None:
        eyes = ()

    eye_boxes = []
    for eye in eyes:
        if len(eye) < 4:
            continue
        ex, ey, ew, eh = (int(value) for value in eye[:4])
        if ew > 0 and eh > 0:
            eye_boxes.append((ex, ey, ew, eh))

    if not eye_boxes:
        return None, "Eye regions were not clear; camera-facing estimate unavailable for this frame."
    if len(eye_boxes) == 1:
        return None, "Only one eye region was detected; camera-facing estimate is uncertain."

    best_pair = None
    best_score = None
    for first_index in range(len(eye_boxes)):
        x1, y1, w1, h1 = eye_boxes[first_index]
        cx1 = x1 + w1 / 2.0
        cy1 = y1 + h1 / 2.0
        for second_index in range(first_index + 1, len(eye_boxes)):
            x2, y2, w2, h2 = eye_boxes[second_index]
            cx2 = x2 + w2 / 2.0
            cy2 = y2 + h2 / 2.0
            vertical_gap = abs(cy1 - cy2)
            separation = abs(cx1 - cx2)
            if vertical_gap > 0.18 * h or separation < 0.18 * w:
                continue

            score = separation - vertical_gap
            if best_score is None or score > best_score:
                best_score = score
                best_pair = (cx1, cy1, cx2, cy2)

    if best_pair is None:
        return None, "Eye regions were not consistent enough for a camera-facing estimate."

    cx1, cy1, cx2, cy2 = best_pair
    eye_mid_x = (cx1 + cx2) / 2.0
    horizontal_offset = abs(eye_mid_x - w / 2.0) / float(max(1, w))
    eye_level_gap = abs(cy1 - cy2) / float(max(1, h))

    if horizontal_offset <= 0.18 and eye_level_gap <= 0.12:
        return True, "Eyes appear roughly level and centered — rough camera-facing estimate (not eye-contact detection)."
    return False, "Eye positions suggest your head may be turned; face the camera more directly (rough estimate)."


def create_video_callback(stats: dict, lock: threading.Lock):
    """
    Create a thread-safe frame processor for streamlit-webrtc.

    Observes only visual setup cues: face visibility, framing, approximate face-box
    size and position, lighting, and an optional rough camera-facing estimate. It does NOT
    identify individuals, record video, detect eye contact, or infer emotions,
    personality, intelligence, honesty, or other sensitive attributes.

    Detector setup and frame processing are fail-safe. Unavailable models are
    reported as unavailable rather than as poor performance.
    """
    face_detector, detector_error = _initialize_face_detector()
    eye_detector, eye_error = _initialize_eye_detector()

    detector_available = face_detector is not None
    camera_facing_available = detector_available and eye_detector is not None
    camera_facing_error = None
    if not detector_available:
        camera_facing_error = "Camera-facing estimate requires face detection."
    elif eye_error:
        camera_facing_error = eye_error

    with lock:
        stats["face_detection_available"] = detector_available
        stats["face_detection_error"] = detector_error
        stats["posture_available"] = detector_available
        stats["camera_facing_available"] = camera_facing_available
        stats["camera_facing_error"] = camera_facing_error

    def video_callback(frame):
        nonlocal detector_available, detector_error, camera_facing_available, camera_facing_error

        frame_received_at = time.monotonic()
        with lock:
            stats["last_frame_at"] = frame_received_at

        try:
            image = frame.to_ndarray(format="bgr24")
            if image is None or image.size == 0 or image.ndim != 3 or image.shape[2] < 3:
                raise ValueError("camera frame is empty or not a BGR image")
            image = _resize_for_processing(image)
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            if gray.size == 0:
                raise ValueError("camera frame is empty after processing")
            height, width = gray.shape
            brightness = float(gray.mean())
        except Exception as error:
            with lock:
                stats["invalid_frames"] = stats.get("invalid_frames", 0) + 1
                stats["last_error"] = f"Invalid camera frame: {error}"
                stats["last_face_visible"] = None
                stats["last_framing_status"] = "invalid"
                stats["last_framing_message"] = "The latest camera frame could not be processed. Check the camera stream or restart the camera."
                stats["last_posture_status"] = "invalid"
                stats["last_posture_message"] = "Face position and size are unavailable for the latest frame."
                stats["last_camera_facing"] = None
                stats["last_camera_facing_message"] = (
                    "Camera-facing estimate is unavailable for the latest frame."
                )
            return frame

        face_found = False
        centered = False
        good_posture_framing = False
        face_center_x_ratio = None
        face_center_y_ratio = None
        face_height_ratio = None
        camera_facing = None
        camera_facing_message = None
        detector_failed = False

        if not detector_available:
            framing_status = "unavailable"
            framing_message = (
                "Face and framing detection are unavailable in this environment. "
                "Camera preview may still work, but framing metrics are not measured."
            )
            posture_status = "unavailable"
            posture_message = (
                "Face position and size are unavailable because face detection is unavailable."
            )
            camera_facing_message = camera_facing_error or "Camera-facing estimate is unavailable."
        else:
            try:
                faces = face_detector.detectMultiScale(
                    gray,
                    scaleFactor=1.2,
                    minNeighbors=5,
                    minSize=(
                        max(30, int(width * 0.08)),
                        max(30, int(height * 0.08)),
                    ),
                )
                if faces is None:
                    faces = ()
            except Exception as error:
                detector_available = False
                detector_error = f"Face detection failed: {error}"
                camera_facing_available = False
                camera_facing_error = "Camera-facing estimate stopped after a face-detection failure."
                faces = ()
                detector_failed = True
                with lock:
                    stats["face_detection_available"] = False
                    stats["face_detection_error"] = detector_error
                    stats["camera_facing_available"] = False
                    stats["camera_facing_error"] = camera_facing_error

            face_found = len(faces) > 0
            if face_found:
                largest_face = max(faces, key=lambda item: item[2] * item[3])
                x, y, w, h = largest_face

                face_center_x = x + w / 2.0
                face_center_y = y + h / 2.0
                face_center_x_ratio = face_center_x / float(max(1, width))
                face_center_y_ratio = face_center_y / float(max(1, height))
                face_height_ratio = h / float(max(1, height))

                # Preserve the original aggregate "centered" statistic while the
                # live framing guidance uses a tighter, more actionable band.
                centered = (
                    0.25 <= face_center_x_ratio <= 0.75
                    and 0.15 <= face_center_y_ratio <= 0.85
                )
                framing_status, framing_message = _framing_feedback(
                    face_center_x_ratio, face_center_y_ratio
                )
                posture_status, posture_message = _face_size_feedback(
                    face_height_ratio,
                    face_center_y_ratio,
                    centered,
                )
                good_posture_framing = posture_status == "good"

                if camera_facing_available:
                    try:
                        camera_facing, camera_facing_message = _estimate_camera_facing(
                            gray,
                            (x, y, w, h),
                            eye_detector,
                        )
                    except Exception as error:
                        camera_facing_available = False
                        camera_facing_error = f"Camera-facing estimate failed: {error}"
                        camera_facing = None
                        camera_facing_message = "Camera-facing estimate is unavailable."
                        with lock:
                            stats["camera_facing_available"] = False
                            stats["camera_facing_error"] = camera_facing_error
                else:
                    camera_facing_message = (
                        camera_facing_error or "Camera-facing estimate is unavailable."
                    )
            elif detector_failed or not detector_available:
                framing_status = "unavailable"
                framing_message = (
                    "Face and framing detection stopped after a detector error. "
                    "Camera preview may still work, but framing metrics are not measured."
                )
                posture_status = "unavailable"
                posture_message = (
                    "Face position and size are unavailable because face detection stopped."
                )
                camera_facing_message = (
                    camera_facing_error or "Camera-facing estimate is unavailable."
                )
            else:
                framing_status = "no_face"
                framing_message = "Face not detected — move into the camera frame."
                posture_status = "no_face"
                posture_message = "Face position and size are unavailable until your face is visible."
                camera_facing_message = (
                    "Camera-facing estimate is unavailable while your face is not detected."
                    if camera_facing_available
                    else (camera_facing_error or "Camera-facing estimate is unavailable.")
                )

        with lock:
            stats["frames"] = stats.get("frames", 0) + 1
            if face_found:
                stats["face_frames"] = stats.get("face_frames", 0) + 1
            if centered:
                stats["centered_frames"] = stats.get("centered_frames", 0) + 1
            if good_posture_framing:
                stats["posture_frames"] = stats.get("posture_frames", 0) + 1
            stats["brightness_total"] = stats.get("brightness_total", 0.0) + brightness
            stats["last_frame_at"] = frame_received_at
            stats["last_face_visible"] = face_found
            stats["last_face_center_x_ratio"] = face_center_x_ratio
            stats["last_face_center_y_ratio"] = face_center_y_ratio
            stats["last_face_height_ratio"] = face_height_ratio
            stats["last_framing_status"] = framing_status
            stats["last_framing_message"] = framing_message
            stats["last_posture_status"] = posture_status
            stats["last_posture_message"] = posture_message
            stats["last_camera_facing"] = camera_facing if camera_facing_available else None
            stats["last_camera_facing_message"] = camera_facing_message
            stats["last_error"] = None
            stats["face_detection_available"] = detector_available
            stats["face_detection_error"] = detector_error
            stats["posture_available"] = detector_available
            stats["camera_facing_available"] = camera_facing_available
            stats["camera_facing_error"] = camera_facing_error

        return frame

    return video_callback


def _lighting_observation(avg_brightness: int) -> str:
    if avg_brightness < 65:
        return "Lighting appeared dim; facing a front light source can improve visibility."
    if avg_brightness > 215:
        return "Lighting appeared very bright; avoid strong backlight behind you."
    return "Camera lighting level was balanced."


def get_video_report(stats: dict, lock: threading.Lock) -> dict:
    """Compute aggregate metrics plus current, non-stale visual setup feedback."""
    with lock:
        frames = stats.get("frames", 0)
        face_frames = stats.get("face_frames", 0)
        centered_frames = stats.get("centered_frames", 0)
        posture_frames = stats.get("posture_frames", 0)
        brightness_total = stats.get("brightness_total", 0.0)
        invalid_frames = stats.get("invalid_frames", 0)
        face_detection_available = stats.get("face_detection_available")
        face_detection_error = stats.get("face_detection_error")
        posture_available = stats.get("posture_available")
        camera_facing_available = bool(stats.get("camera_facing_available", False))
        camera_facing_error = stats.get("camera_facing_error")
        last_frame_at = stats.get("last_frame_at")
        last_face_visible = stats.get("last_face_visible")
        last_framing_status = stats.get("last_framing_status")
        last_framing_message = stats.get("last_framing_message")
        last_posture_status = stats.get("last_posture_status")
        last_posture_message = stats.get("last_posture_message")
        last_camera_facing = stats.get("last_camera_facing")
        last_camera_facing_message = stats.get("last_camera_facing_message")
        last_error = stats.get("last_error")

    if face_detection_available is None:
        # Legacy/manually-seeded stats predate the availability flag.
        face_detection_available = True
    if posture_available is None:
        posture_available = face_detection_available

    frame_age = None
    is_stale = False
    if last_frame_at is not None:
        frame_age = max(0.0, time.monotonic() - last_frame_at)
        is_stale = frame_age > STALE_AFTER_SECONDS

    metrics_available = bool(face_detection_available and frames > 0)
    report = {
        "frames_analyzed": frames,
        "face_visibility": 0,
        "centered_framing": 0,
        "face_position_size": 0,
        "posture_framing": 0,
        "brightness": 0,
        "metrics_available": metrics_available,
        "face_detection_available": face_detection_available,
        "face_detection_error": face_detection_error,
        "posture_available": posture_available,
        "camera_facing_available": camera_facing_available,
        "camera_facing_error": camera_facing_error,
        "invalid_frames": invalid_frames,
        "frame_age_seconds": round(frame_age, 1) if frame_age is not None else None,
        "is_stale": is_stale,
        "live_status_available": False,
        "live_face_visible": None,
        "live_framing_status": "no_frames",
        "live_framing_message": "No camera frames have been analyzed yet.",
        "live_posture_status": "no_frames",
        "live_posture_message": "Face position and size are unavailable until camera frames arrive.",
        "live_camera_facing": None,
        "live_camera_facing_message": (
            "Camera-facing estimate is unavailable until camera frames arrive."
        ),
        "last_error": last_error,
    }

    if frames == 0:
        if invalid_frames and last_framing_status == "invalid":
            report["live_framing_status"] = "invalid"
            report["live_framing_message"] = last_framing_message or (
                "The latest camera frame could not be processed. Check the camera stream or restart the camera."
            )
            report["live_posture_status"] = "invalid"
            report["live_posture_message"] = last_posture_message or (
                "Face position and size are unavailable for the latest frame."
            )
        report["observations"] = [
            (
                "The first camera frame could not be processed. Check the camera stream or restart the camera."
                if invalid_frames and last_framing_status == "invalid"
                else "No camera frames were analyzed (camera not started or unavailable)."
            )
        ]
        if invalid_frames:
            report["observations"].append(
                f"{invalid_frames} camera frame(s) could not be processed."
            )
        return report

    avg_brightness = round(brightness_total / frames)
    report["brightness"] = avg_brightness

    if not face_detection_available:
        report["live_framing_status"] = "unavailable"
        report["live_framing_message"] = (
            "Face and framing detection are unavailable in this environment; "
            "only frame count and lighting were measured."
        )
        report["live_posture_status"] = "unavailable"
        report["live_posture_message"] = (
            "Face position and size are unavailable because face detection is unavailable."
        )
        report["live_camera_facing_message"] = (
            camera_facing_error or "Camera-facing estimate is unavailable."
        )
        report["observations"] = [
            "Face detection is unavailable in this installation; "
            "only frame count and lighting were measured.",
            _lighting_observation(avg_brightness),
        ]
        if invalid_frames:
            report["observations"].append(
                f"{invalid_frames} camera frame(s) could not be processed."
            )
        return report

    face_vis = round(face_frames / frames * 100)
    centered_pct = round(centered_frames / frames * 100)
    posture_pct = round(posture_frames / frames * 100)
    report["face_visibility"] = face_vis
    report["centered_framing"] = centered_pct
    report["face_position_size"] = posture_pct
    report["posture_framing"] = posture_pct

    observations = []
    if face_vis >= 80:
        observations.append("Your face remained clearly visible in the camera frame.")
    elif face_vis >= 40:
        observations.append("Your face moved out of frame occasionally; check camera angle.")
    else:
        observations.append("Face visibility was low; ensure your camera faces you directly.")

    if posture_pct >= 75:
        observations.append("Approximate face position and size looked steady in the frame.")
    else:
        observations.append("Try positioning your face more centrally and adjusting its apparent size in the frame.")

    observations.append(_lighting_observation(avg_brightness))
    if invalid_frames:
        observations.append(f"{invalid_frames} camera frame(s) could not be processed.")

    report["observations"] = observations

    if is_stale:
        report["live_framing_status"] = "stale"
        report["live_framing_message"] = (
            "Live framing status is stale — no processed camera frames have arrived recently."
        )
        report["live_posture_status"] = "stale"
        report["live_posture_message"] = "Face position and size status is stale."
        report["live_camera_facing_message"] = "Camera-facing status is stale."
        return report

    if last_framing_status == "invalid":
        report["live_framing_status"] = "invalid"
        report["live_framing_message"] = (
            last_framing_message or "The latest camera frame could not be processed."
        )
        report["live_posture_status"] = "invalid"
        report["live_posture_message"] = (
            last_posture_message or "Face position and size are unavailable for the latest frame."
        )
        report["live_camera_facing_message"] = (
            last_camera_facing_message
            or "Camera-facing estimate is unavailable for the latest frame."
        )
        return report

    if last_face_visible is None:
        report["live_framing_status"] = "unavailable"
        report["live_framing_message"] = "Live framing status is unavailable for this session."
        report["live_posture_status"] = "unavailable"
        report["live_posture_message"] = "Live face position and size are unavailable for this session."
        report["live_camera_facing_message"] = (
            "Live camera-facing status is unavailable for this session."
        )
        return report

    report["live_status_available"] = True
    report["live_face_visible"] = bool(last_face_visible)
    report["live_framing_status"] = last_framing_status or "no_face"
    report["live_framing_message"] = last_framing_message or "Framing estimate unavailable."
    report["live_posture_status"] = last_posture_status or "unavailable"
    report["live_posture_message"] = last_posture_message or "Approximate face position and size estimate unavailable."
    report["live_camera_facing"] = last_camera_facing if camera_facing_available else None
    report["live_camera_facing_message"] = (
        last_camera_facing_message
        or camera_facing_error
        or "Camera-facing estimate unavailable."
    )

    if report["live_face_visible"]:
        observations.append(f"Live framing: {report['live_framing_message']}")
    else:
        observations.append("Live: Face is not currently detected; move into the camera frame.")

    return report
