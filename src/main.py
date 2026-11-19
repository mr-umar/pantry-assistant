import sys
import os
import time
import socket
import msgpack
import threading
import argparse
from unittest.mock import MagicMock

# Mock pyaudio to prevent edge_impulse_linux from failing on headless Linux
sys.modules['pyaudio'] = MagicMock()

import cv2
import numpy as np
from flask import Flask, render_template, Response, request, jsonify
from rapidocr_onnxruntime import RapidOCR
from edge_impulse_linux.image import ImageImpulseRunner

from barcode_service import (
    decode_barcode_from_frame,
    query_open_food_facts,
    is_scanner_available,
    get_mock_barcode_product,
    OFF_ATTRIBUTION,
    OFF_PROJECT_URL
)

# Absolute paths resolution
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(SCRIPT_DIR, "templates")
MODEL_FILE = os.path.join(SCRIPT_DIR, "model.eim")
ROUTER_SOCKET = "/var/run/arduino-router.sock"

app = Flask(__name__, template_folder=TEMPLATES_DIR)

VERSION = "2.0.0"

# Detection parameters
CONFIDENCE_THRESHOLD = 0.80
MIN_DISTANCE_MM = 250
MAX_DISTANCE_MM = 500
STABLE_SAMPLES = 10
STABLE_TOLERANCE_MM = 30
DETECTION_COOLDOWN_SEC = 2.0

# Video streaming parameters
STREAM_WIDTH = 640
STREAM_HEIGHT = 360
STREAM_JPEG_QUALITY = 70

# Global state variables
camera_index = 0
cap = None
current_frame_1080 = None
frame_lock = threading.Lock()

# Recognition mode: 'auto', 'barcode', 'model', 'ocr'
current_mode = "auto"

latest_distance = -1
latest_status = "Waiting for stable object (1s) at 25-50 cm..."
latest_result = "-"
latest_process_time = 0.0

detection_counter = 0
latest_detection = {
    "id": 0,
    "type": "none",
    "label": "",
    "score": 0.0,
    "text": "",
    "spoken_text": "",
    "timestamp": 0.0,
    "source": "",
    "barcode": "",
    "brand": ""
}

# Initialize RapidOCR
ocr_engine = RapidOCR()

# Initialize Edge Impulse Runner
runner = None
if os.path.isfile(MODEL_FILE):
    try:
        print(f"[INIT] Loading Edge Impulse model from: {MODEL_FILE}")
        runner = ImageImpulseRunner(MODEL_FILE)
        model_info = runner.init()
        print(f"[INIT] Model loaded successfully: {model_info.get('project', {}).get('name', 'N/A')}")
        print(f"[INIT] Model labels: {model_info['model_parameters']['labels']}")
    except Exception as e:
        print(f"[ERROR] Failed to initialize Edge Impulse model: {e}")
        runner = None
else:
    print(f"[WARN] Model file not found at: {MODEL_FILE}. Fallback OCR & Barcode will run.")

print(f"[INIT] Pantry Assistant v{VERSION} ready. Barcode scanner available: {is_scanner_available()}")


def read_modulino_distance():
    """Reads real-time distance from STM32 through the arduino-router UNIX socket."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            s.connect(ROUTER_SOCKET)
            payload = msgpack.packb([0, 1, "get_distance", [""]])
            s.sendall(payload)
            response = msgpack.unpackb(s.recv(1024))

            if len(response) >= 4 and response[2] is None:
                val = response[3]
                if isinstance(val, (int, float)):
                    return int(val)
                elif isinstance(val, str) and val.strip().lstrip('-').isdigit():
                    return int(val.strip())
            return -1
    except Exception:
        return -1


def get_available_cameras():
    cameras = []
    v4l_path = "/sys/class/video4linux"
    if os.path.isdir(v4l_path):
        for entry in sorted(os.listdir(v4l_path)):
            if entry.startswith("video"):
                idx_str = entry[5:]
                if idx_str.isdigit():
                    idx = int(idx_str)
                    name_file = os.path.join(v4l_path, entry, "name")
                    name = f"Camera {idx} (/dev/{entry})"
                    if os.path.isfile(name_file):
                        try:
                            with open(name_file, "r") as f:
                                dev_name = f.read().strip()
                                if dev_name:
                                    name = f"{dev_name} (/dev/{entry})"
                        except Exception:
                            pass
                    cameras.append({"index": idx, "name": name, "device": f"/dev/{entry}"})
    if not cameras:
        for i in range(6):
            cameras.append({"index": i, "name": f"Camera {i} (/dev/video{i})", "device": f"/dev/video{i}"})
    return cameras


def camera_reader_thread():
    global cap, camera_index, current_frame_1080
    consecutive_failures = 0
    while True:
        target_index = camera_index
        if cap is None or not cap.isOpened():
            print(f"[CAMERA] Attempting to open camera index {target_index}...")
            test_cap = cv2.VideoCapture(target_index)
            if test_cap.isOpened():
                ret, _ = test_cap.read()
                if ret:
                    test_cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
                    test_cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
                    test_cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    with frame_lock:
                        cap = test_cap
                    consecutive_failures = 0
                    print(f"[CAMERA] Successfully opened camera index {target_index}")
                else:
                    test_cap.release()
                    consecutive_failures += 1
                    time.sleep(1.5)
            else:
                test_cap.release()
                consecutive_failures += 1
                time.sleep(1.5)

            if consecutive_failures >= 3:
                cams = get_available_cameras()
                for c in cams:
                    idx = c["index"]
                    if idx != target_index:
                        print(f"[CAMERA] Probing alternate camera index {idx} ({c['name']})...")
                        probe_cap = cv2.VideoCapture(idx)
                        if probe_cap.isOpened():
                            ret, _ = probe_cap.read()
                            if ret:
                                probe_cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
                                probe_cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
                                probe_cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                                with frame_lock:
                                    camera_index = idx
                                    cap = probe_cap
                                print(f"[CAMERA] Switched to working camera index {idx}")
                                consecutive_failures = 0
                                break
                            probe_cap.release()
                        else:
                            probe_cap.release()
                consecutive_failures = 0
            continue

        if camera_index != target_index:
            with frame_lock:
                if cap is not None:
                    cap.release()
                    cap = None
            continue

        success, frame = cap.read()
        if success:
            with frame_lock:
                current_frame_1080 = frame
        else:
            time.sleep(0.02)


def run_model_inference(frame_bgr):
    """Matches the exact inference logic for FOMO and Classification."""
    if runner is None:
        return None, 0.0

    rgb_frame = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    features, _ = runner.get_features_from_image(rgb_frame)
    res = runner.classify(features)

    best_label = None
    best_score = 0.0
    result_data = res.get("result", {})

    if "bounding_boxes" in result_data:
        for bb in result_data["bounding_boxes"]:
            score = bb.get("value", 0.0)
            if score > best_score:
                best_score = score
                best_label = bb.get("label", "unknown")

    elif "classification" in result_data:
        for label, score in result_data["classification"].items():
            if score > best_score:
                best_score = score
                best_label = label

    return best_label, best_score


def run_ocr_inference(frame_bgr):
    """Executes RapidOCR fallback and concatenates detected text lines."""
    results, _ = ocr_engine(frame_bgr)
    extracted = []
    if results:
        for item in results:
            extracted.append(item[1])
        return " ".join(extracted)
    return "No text identified"


def process_frame_detection(frame_to_process, dist=-1):
    """
    Executes identification pipeline based on the active mode (auto, barcode, model, ocr).
    In 'auto' mode:
      1. Tries Barcode reading + Open Food Facts.
      2. If no barcode is detected, runs Edge Impulse ML Model.
      3. If model confidence is low (<80%), falls back to RapidOCR.
    """
    global detection_counter, latest_detection, latest_result, latest_process_time, latest_status
    if frame_to_process is None:
        return None

    t0 = time.time()
    dist_info = f" at {dist} mm" if dist > 0 else ""

    # -------------------------------------------------------------
    # 1. Barcode Mode or Auto Mode (Barcode Priority)
    # -------------------------------------------------------------
    if current_mode in ("auto", "barcode") and is_scanner_available():
        code, b_type = decode_barcode_from_frame(frame_to_process)
        if code:
            latest_status = f"Barcode {code} found. Querying Open Food Facts..."
            prod_info = query_open_food_facts(code)

            if prod_info and (prod_info.get("found") or current_mode == "barcode"):
                detection_counter += 1
                latest_result = f"Barcode: {prod_info['display_name']}"
                latest_detection = {
                    "id": detection_counter,
                    "type": "barcode",
                    "label": prod_info["product_name"],
                    "brand": prod_info.get("brand", ""),
                    "barcode": prod_info.get("barcode", code),
                    "score": 1.0,
                    "text": latest_result,
                    "spoken_text": prod_info["spoken_text"],
                    "source": prod_info.get("source", "Open Food Facts"),
                    "attribution": prod_info.get("attribution", OFF_ATTRIBUTION),
                    "url": prod_info.get("url", ""),
                    "timestamp": time.time()
                }
                print(f"[BARCODE] {latest_result} (via {prod_info.get('source')}){dist_info}")
                latest_process_time = time.time() - t0
                latest_status = f"Identified: {prod_info['product_name']}"
                return latest_detection

        elif current_mode == "barcode":
            detection_counter += 1
            latest_result = "No barcode detected"
            latest_detection = {
                "id": detection_counter,
                "type": "barcode",
                "label": "No barcode detected",
                "brand": "",
                "barcode": "",
                "score": 0.0,
                "text": latest_result,
                "spoken_text": "No barcode detected. Align packaging barcode.",
                "source": "Open Food Facts",
                "attribution": OFF_ATTRIBUTION,
                "url": "",
                "timestamp": time.time()
            }
            latest_process_time = time.time() - t0
            latest_status = "No barcode detected"
            return latest_detection

    # -------------------------------------------------------------
    # 2. OCR Only Mode
    # -------------------------------------------------------------
    if current_mode == "ocr":
        ocr_text = run_ocr_inference(frame_to_process)
        detection_counter += 1
        latest_result = f"OCR: {ocr_text}"
        spoken_msg = f"Text detected: {ocr_text}" if ocr_text != "No text identified" else "No readable text detected"
        latest_detection = {
            "id": detection_counter,
            "type": "ocr",
            "label": ocr_text,
            "brand": "",
            "barcode": "",
            "score": 0.0,
            "text": latest_result,
            "spoken_text": spoken_msg,
            "source": "RapidOCR",
            "timestamp": time.time()
        }
        print(f"[OCR] {latest_result}{dist_info}")
        latest_process_time = time.time() - t0
        latest_status = f"Identified: {ocr_text}"
        return latest_detection

    # -------------------------------------------------------------
    # 3. Model Inference (Auto mode fallback or Model mode)
    # -------------------------------------------------------------
    # Evaluation 1 with Edge Impulse Model
    label1, score1 = run_model_inference(frame_to_process)

    if label1 is not None and score1 >= CONFIDENCE_THRESHOLD:
        detection_counter += 1
        latest_result = f"Model: {label1} ({score1:.2f})"
        latest_detection = {
            "id": detection_counter,
            "type": "model",
            "label": label1,
            "brand": "",
            "barcode": "",
            "score": float(score1),
            "text": latest_result,
            "spoken_text": f"Detected: {label1}",
            "source": "Edge Impulse",
            "timestamp": time.time()
        }
        print(f"[DETECTION] {latest_result} (confirmed in 1st evaluation >= 80%){dist_info}")
        latest_process_time = time.time() - t0
        latest_status = f"Identified: {label1}"
        return latest_detection

    # First evaluation was < 80%. Short pause to capture second frame and re-evaluate
    score1_str = f"{score1:.2f}" if label1 else "0.00"
    print(f"[MODEL CHECK] 1st eval low: {label1} ({score1_str}) < 80%. Running 2nd evaluation...")
    latest_status = f"1st evaluation < 80% ({score1_str}). Verifying frame 2..."

    time.sleep(0.15)
    with frame_lock:
        frame_to_process_2 = None if current_frame_1080 is None else current_frame_1080.copy()
    if frame_to_process_2 is None:
        frame_to_process_2 = frame_to_process

    # Evaluation 2 with Edge Impulse Model
    label2, score2 = run_model_inference(frame_to_process_2)

    if label2 is not None and score2 >= CONFIDENCE_THRESHOLD:
        detection_counter += 1
        latest_result = f"Model: {label2} ({score2:.2f})"
        latest_detection = {
            "id": detection_counter,
            "type": "model",
            "label": label2,
            "brand": "",
            "barcode": "",
            "score": float(score2),
            "text": latest_result,
            "spoken_text": f"Detected: {label2}",
            "source": "Edge Impulse",
            "timestamp": time.time()
        }
        print(f"[DETECTION] {latest_result} (confirmed in 2nd evaluation){dist_info}")
        latest_process_time = time.time() - t0
        latest_status = f"Identified: {label2}"
        return latest_detection

    # -------------------------------------------------------------
    # 4. Fallback to RapidOCR
    # -------------------------------------------------------------
    score2_str = f"{score2:.2f}" if label2 else "0.00"
    print(f"[MODEL LOW] Both evaluations < 80% (eval 1: {score1_str}, eval 2: {score2_str}). Running OCR...")
    latest_status = f"Confidence < 80% ({score1_str}, {score2_str}). Running OCR..."

    ocr_text = run_ocr_inference(frame_to_process_2)
    detection_counter += 1
    latest_result = f"OCR Fallback: {ocr_text}"
    spoken_msg = f"Text detected: {ocr_text}" if ocr_text != "No text identified" else "No readable text detected"
    latest_detection = {
        "id": detection_counter,
        "type": "ocr",
        "label": ocr_text,
        "brand": "",
        "barcode": "",
        "score": 0.0,
        "text": latest_result,
        "spoken_text": spoken_msg,
        "source": "RapidOCR",
        "timestamp": time.time()
    }
    print(f"[FALLBACK] {latest_result}{dist_info}")

    latest_process_time = time.time() - t0
    latest_status = f"Identified: {latest_detection['label']}"
    return latest_detection


def automation_worker():
    """Monitors stability for 1.0s (10 samples) between 250mm and 500mm and runs the detection pipeline."""
    global latest_distance, latest_status, latest_result, latest_process_time
    global detection_counter, latest_detection
    history = []

    while True:
        dist = read_modulino_distance()
        latest_distance = dist

        # Range filter
        if dist < MIN_DISTANCE_MM or dist > MAX_DISTANCE_MM:
            history.clear()
            latest_status = "Waiting for object at 25-50 cm..."
            time.sleep(0.1)
            continue

        history.append(dist)
        if len(history) > STABLE_SAMPLES:
            history.pop(0)

        # Stability verification (1 second = 10 consecutive samples within tolerance)
        is_stable = False
        if len(history) == STABLE_SAMPLES:
            diff = max(history) - min(history)
            if diff <= STABLE_TOLERANCE_MM:
                is_stable = True
            else:
                latest_status = f"Object moving (delta: {diff}mm)..."
        else:
            latest_status = f"Stabilizing object ({len(history)}/10)..."

        if is_stable:
            with frame_lock:
                frame_to_process = None if current_frame_1080 is None else current_frame_1080.copy()

            if frame_to_process is not None:
                latest_status = f"Object stable (1s) at {dist} mm. Evaluating..."
                process_frame_detection(frame_to_process, dist=dist)
                history.clear()
                time.sleep(DETECTION_COOLDOWN_SEC)

        time.sleep(0.1)


def get_video_stream():
    global current_frame_1080
    placeholder_frame = np.zeros((STREAM_HEIGHT, STREAM_WIDTH, 3), dtype=np.uint8)
    cv2.putText(placeholder_frame, "Camera offline - select device below", (int(STREAM_WIDTH * 0.08), int(STREAM_HEIGHT * 0.5)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (200, 200, 200), 2, cv2.LINE_AA)
    ret, placeholder_jpeg = cv2.imencode('.jpg', placeholder_frame, [cv2.IMWRITE_JPEG_QUALITY, STREAM_JPEG_QUALITY])
    placeholder_bytes = placeholder_jpeg.tobytes()

    while True:
        with frame_lock:
            frame = None if current_frame_1080 is None else current_frame_1080.copy()

        if frame is None:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + placeholder_bytes + b'\r\n')
            time.sleep(0.25)
            continue

        frame_preview = cv2.resize(frame, (STREAM_WIDTH, STREAM_HEIGHT), interpolation=cv2.INTER_AREA)
        ret, buffer = cv2.imencode('.jpg', frame_preview, [cv2.IMWRITE_JPEG_QUALITY, STREAM_JPEG_QUALITY])
        if ret:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
        time.sleep(0.05)


@app.route('/')
def index():
    return render_template("index.html")


@app.route('/videofeed')
def videofeed():
    return Response(get_video_stream(), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/telemetry')
def telemetry():
    return jsonify({
        "distance": latest_distance,
        "status": latest_status,
        "result": latest_result,
        "time": latest_process_time,
        "detection": latest_detection,
        "camera_index": camera_index,
        "camera_opened": bool(cap and cap.isOpened()),
        "mode": current_mode,
        "version": VERSION,
        "barcode_scanner_available": is_scanner_available(),
        "attribution": OFF_ATTRIBUTION
    })


@app.route('/api/mode', methods=['GET', 'POST'])
def handle_mode():
    global current_mode
    if request.method == 'POST' or request.args.get('mode'):
        new_mode = request.args.get('mode')
        if not new_mode and request.is_json:
            new_mode = request.json.get('mode')
        if new_mode in ['auto', 'barcode', 'model', 'ocr']:
            current_mode = new_mode
            print(f"[MODE] Switched recognition mode to: {current_mode}")
            return jsonify({"status": "ok", "mode": current_mode})
        return jsonify({"status": "error", "message": "Invalid mode. Choose from: auto, barcode, model, ocr"}), 400

    return jsonify({
        "mode": current_mode,
        "available_modes": ["auto", "barcode", "model", "ocr"],
        "barcode_scanner_available": is_scanner_available()
    })


@app.route('/api/barcode', methods=['GET'])
def lookup_barcode_endpoint():
    code = request.args.get('code')
    if not code:
        return jsonify({"status": "error", "message": "Missing 'code' query parameter"}), 400
    result = query_open_food_facts(code)
    return jsonify({"status": "ok", "data": result})


@app.route('/api/cameras', methods=['GET'])
def list_cameras():
    return jsonify({
        "current_index": camera_index,
        "is_opened": bool(cap and cap.isOpened()),
        "cameras": get_available_cameras()
    })


@app.route('/api/camera', methods=['GET', 'POST'])
def select_camera():
    global camera_index, cap, current_frame_1080
    new_idx = request.args.get('index')
    if new_idx is None and request.is_json:
        new_idx = request.json.get('index')
    if new_idx is not None:
        try:
            target_idx = int(new_idx)
            with frame_lock:
                if cap is not None:
                    cap.release()
                    cap = None
                camera_index = target_idx
                current_frame_1080 = None
            print(f"[CAMERA] Switched to index {camera_index} via API")
            return jsonify({
                "status": "ok",
                "current_index": camera_index
            })
        except ValueError:
            return jsonify({"status": "error", "message": "Invalid camera index"}), 400

    return jsonify({
        "current_index": camera_index,
        "is_opened": bool(cap and cap.isOpened())
    })


@app.route('/api/force_detection', methods=['GET', 'POST'])
def force_detection():
    with frame_lock:
        frame_to_process = None if current_frame_1080 is None else current_frame_1080.copy()

    if frame_to_process is None:
        return jsonify({"status": "error", "message": "No frame available from camera"}), 400

    detection = process_frame_detection(frame_to_process, dist=latest_distance)
    return jsonify({
        "status": "ok",
        "detection": detection,
        "time": latest_process_time,
        "distance": latest_distance
    })


@app.route('/api/test_detection', methods=['GET', 'POST'])
def test_detection():
    global detection_counter, latest_detection, latest_result
    label = request.args.get('label', 'Canned Chickpeas')
    det_type = request.args.get('type', 'model')
    sample = request.args.get('sample', 'garbanzos')

    try:
        score = float(request.args.get('score', 0.95))
    except (ValueError, TypeError):
        score = 0.95

    detection_counter += 1

    if det_type == 'barcode':
        mock_prod = get_mock_barcode_product(sample)
        if label and label != 'Canned Chickpeas':
            mock_prod['product_name'] = label
            mock_prod['display_name'] = f"{label} (Open Food Facts)"
            mock_prod['spoken_text'] = f"Detected: {label}"

        latest_result = f"Barcode: {mock_prod['display_name']}"
        spoken = mock_prod['spoken_text']
        latest_detection = {
            "id": detection_counter,
            "type": "barcode",
            "label": mock_prod["product_name"],
            "brand": mock_prod.get("brand", ""),
            "barcode": mock_prod.get("barcode", "8410293012841"),
            "score": 1.0,
            "text": latest_result,
            "spoken_text": spoken,
            "source": "Open Food Facts",
            "attribution": mock_prod.get("attribution", OFF_ATTRIBUTION),
            "url": mock_prod.get("url", ""),
            "timestamp": time.time()
        }
    elif det_type == 'model':
        latest_result = f"Model: {label} ({score:.2f})"
        spoken = f"Detected: {label}"
        latest_detection = {
            "id": detection_counter,
            "type": "model",
            "label": label,
            "brand": "",
            "barcode": "",
            "score": score,
            "text": latest_result,
            "spoken_text": spoken,
            "source": "Edge Impulse",
            "timestamp": time.time()
        }
    else:
        latest_result = f"OCR Fallback: {label}"
        spoken = f"Text detected: {label}"
        latest_detection = {
            "id": detection_counter,
            "type": "ocr",
            "label": label,
            "brand": "",
            "barcode": "",
            "score": 0.0,
            "text": latest_result,
            "spoken_text": spoken,
            "source": "RapidOCR",
            "timestamp": time.time()
        }

    return jsonify({"status": "ok", "detection": latest_detection})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Pantry Assistant V2 - Arduino UNO Q")
    parser.add_argument("--mode", choices=["auto", "barcode", "model", "ocr"], default="auto", help="Initial recognition mode")
    parser.add_argument("--port", type=int, default=5000, help="Web server port (default: 5000)")
    parser.add_argument("--v1", action="store_true", help="Run in V1 compatibility mode (model + OCR fallback only)")
    args, _ = parser.parse_known_args()

    if args.v1:
        current_mode = "model"
        print("[INIT] Running in V1 compatibility mode (Model + RapidOCR only)")
    else:
        current_mode = args.mode
        print(f"[INIT] Running in V2 mode with Open Food Facts support (Active mode: {current_mode})")

    threading.Thread(target=camera_reader_thread, daemon=True).start()
    threading.Thread(target=automation_worker, daemon=True).start()
    app.run(host='0.0.0.0', port=args.port, debug=False, threaded=True)
