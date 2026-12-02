import threading

import cv2


def init_video_stats() -> dict:
    """Return a clean video observation accumulator dictionary."""
    return {
        "frames": 0,
        "face_frames": 0,
        "centered_frames": 0,
        "posture_frames": 0,
        "brightness_total": 0.0,
    }


def create_video_callback(stats: dict, lock: threading.Lock):
    """
    Create a thread-safe frame processor for streamlit-webrtc.

    Observes only basic camera metrics (face visibility, centered framing,
    head-and-shoulders framing posture, and lighting brightness).
    Does NOT identify individuals, record video, or infer emotions/personality.
    """
    face_detector = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )

    def video_callback(frame):
        image = frame.to_ndarray(format="bgr24")
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        faces = face_detector.detectMultiScale(
            gray,
            scaleFactor=1.2,
            minNeighbors=5,
            minSize=(60, 60),
        )

        height, width = gray.shape
        brightness = float(gray.mean())

        face_found = len(faces) > 0
        centered = False
        good_posture_framing = False

        if face_found:
            largest_face = max(faces, key=lambda item: item[2] * item[3])
            x, y, w, h = largest_face

            face_center_x = x + w / 2.0
            face_center_y = y + h / 2.0

            centered = (
                0.25 * width <= face_center_x <= 0.75 * width
                and 0.15 * height <= face_center_y <= 0.85 * height
            )

            # Basic camera framing/posture check: upper-frame alignment and comfortable distance
            height_ratio = h / float(max(1, height))
            vertical_ratio = face_center_y / float(max(1, height))
            good_posture_framing = (
                centered
                and 0.12 <= height_ratio <= 0.62
                and 0.18 <= vertical_ratio <= 0.68
            )

        with lock:
            stats["frames"] += 1
            if face_found:
                stats["face_frames"] += 1
            if centered:
                stats["centered_frames"] += 1
            if good_posture_framing:
                stats["posture_frames"] += 1
            stats["brightness_total"] += brightness

        return frame

    return video_callback


def get_video_report(stats: dict, lock: threading.Lock) -> dict:
    """Compute percentage summary and limited visual setup observations."""
    with lock:
        frames = stats.get("frames", 0)
        face_frames = stats.get("face_frames", 0)
        centered_frames = stats.get("centered_frames", 0)
        posture_frames = stats.get("posture_frames", 0)
        brightness_total = stats.get("brightness_total", 0.0)

    if frames == 0:
        return {
            "frames_analyzed": 0,
            "face_visibility": 0,
            "centered_framing": 0,
            "posture_framing": 0,
            "brightness": 0,
            "observations": [
                "No camera frames were analyzed (camera not started or unavailable)."
            ],
        }

    face_vis = round(face_frames / frames * 100)
    centered_pct = round(centered_frames / frames * 100)
    posture_pct = round(posture_frames / frames * 100)
    avg_brightness = round(brightness_total / frames)

    observations = []
    if face_vis >= 80:
        observations.append("Your face remained clearly visible in the camera frame.")
    elif face_vis >= 40:
        observations.append("Your face moved out of frame occasionally; check camera angle.")
    else:
        observations.append("Face visibility was low; ensure your camera faces you directly.")

    if posture_pct >= 75:
        observations.append("Head-and-shoulders camera framing looked steady.")
    else:
        observations.append("Try sitting slightly more centered at eye level for steadier framing.")

    if avg_brightness < 65:
        observations.append("Lighting appeared dim; facing a front light source can improve visibility.")
    elif avg_brightness > 215:
        observations.append("Lighting appeared very bright; avoid strong backlight behind you.")
    else:
        observations.append("Camera lighting level was balanced.")

    return {
        "frames_analyzed": frames,
        "face_visibility": face_vis,
        "centered_framing": centered_pct,
        "posture_framing": posture_pct,
        "brightness": avg_brightness,
        "observations": observations,
    }
