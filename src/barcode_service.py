"""
Barcode detection and Open Food Facts product identification service.

Part of Pantry Assistant V2.
Provides barcode scanning from camera frames and queries Open Food Facts API v2.
Data from Open Food Facts is licensed under the Open Database License (ODbL) v1.0:
https://opendatacommons.org/licenses/odbl/1-0/
"""

import json
import urllib.request
import urllib.error
import time

try:
    import cv2
except ImportError:
    cv2 = None

try:
    from pyzbar.pyzbar import decode as pyzbar_decode
    PYZBAR_AVAILABLE = True
except (ImportError, Exception):
    pyzbar_decode = None
    PYZBAR_AVAILABLE = False


# Open Food Facts API constants
OFF_API_URL = "https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
OFF_FIELDS = "product_name,product_name_es,product_name_en,generic_name,brands,quantity"
OFF_USER_AGENT = "PantryAssistant/2.0 (Linux; Arduino-UNO-Q; +https://github.com/mr-umar/pantry-assistant)"
OFF_ATTRIBUTION = "Data from Open Food Facts (ODbL)"
OFF_PROJECT_URL = "https://world.openfoodfacts.org/"

# In-memory cache for barcode lookups (barcode -> result_dict)
_BARCODE_CACHE = {}


def is_scanner_available():
    """Checks if any barcode decoder backend is available."""
    if PYZBAR_AVAILABLE:
        return True
    if cv2 is not None and hasattr(cv2, "barcode") and hasattr(cv2.barcode, "BarcodeDetector"):
        return True
    return False


def decode_barcode_from_frame(frame_bgr):
    """
    Attempts to decode a barcode from a BGR image frame.
    Returns: (barcode_data_str, barcode_type_str) or (None, None).
    """
    if frame_bgr is None:
        return None, None

    # Strategy 1: pyzbar decoder (most reliable for EAN-13, EAN-8, UPC, Code 128)
    if PYZBAR_AVAILABLE and pyzbar_decode is not None:
        # 1a. Full frame
        try:
            results = pyzbar_decode(frame_bgr)
            if results:
                for item in results:
                    raw_data = item.data.decode("utf-8", errors="ignore").strip()
                    if raw_data:
                        return raw_data, item.type
        except Exception:
            pass

        # 1b. Grayscale frame
        if cv2 is not None:
            try:
                gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
                results = pyzbar_decode(gray)
                if results:
                    for item in results:
                        raw_data = item.data.decode("utf-8", errors="ignore").strip()
                        if raw_data:
                            return raw_data, item.type

                # 1c. Center Crop (focusing on the object presented at 25-50 cm)
                h, w = gray.shape[:2]
                cy1, cy2 = int(h * 0.15), int(h * 0.85)
                cx1, cx2 = int(w * 0.15), int(w * 0.85)
                crop = gray[cy1:cy2, cx1:cx2]
                results = pyzbar_decode(crop)
                if results:
                    for item in results:
                        raw_data = item.data.decode("utf-8", errors="ignore").strip()
                        if raw_data:
                            return raw_data, item.type
            except Exception:
                pass

    # Strategy 2: OpenCV BarcodeDetector fallback
    if cv2 is not None and hasattr(cv2, "barcode") and hasattr(cv2.barcode, "BarcodeDetector"):
        try:
            detector = cv2.barcode.BarcodeDetector()
            retval, decoded_info, decoded_type, _ = detector.detectAndDecode(frame_bgr)
            if retval and decoded_info:
                for info, b_type in zip(decoded_info, decoded_type):
                    clean_info = str(info).strip()
                    if clean_info:
                        return clean_info, str(b_type)
        except Exception:
            pass

    return None, None


def query_open_food_facts(barcode, timeout=3.0):
    """
    Queries Open Food Facts API v2 for a given barcode.
    Returns a structured dictionary with product information and spoken text.
    Uses in-memory cache to prevent repeated API calls.
    """
    clean_barcode = str(barcode).strip()
    if not clean_barcode:
        return None

    # Check cache first
    if clean_barcode in _BARCODE_CACHE:
        cached = dict(_BARCODE_CACHE[clean_barcode])
        cached["cached"] = True
        return cached

    url = f"{OFF_API_URL.format(barcode=clean_barcode)}?fields={OFF_FIELDS}"
    headers = {
        "User-Agent": OFF_USER_AGENT,
        "Accept": "application/json"
    }

    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as response:
            if response.status == 200:
                body = response.read().decode("utf-8")
                data = json.loads(body)
                status = data.get("status", 0)

                if status == 1 and "product" in data:
                    prod = data["product"]
                    # Extract best product name (language preference: local / es / en / generic)
                    name = (
                        prod.get("product_name")
                        or prod.get("product_name_es")
                        or prod.get("product_name_en")
                        or prod.get("generic_name")
                        or ""
                    ).strip()

                    brand = (prod.get("brands") or "").strip()
                    qty = (prod.get("quantity") or "").strip()

                    # Compose clean user-facing title and spoken text
                    if name and brand:
                        # Check if brand is already part of the name
                        if brand.lower() in name.lower():
                            display_title = name
                            spoken = f"Detected: {name}"
                        else:
                            display_title = f"{name} ({brand})"
                            spoken = f"Detected: {name}, {brand}"
                    elif name:
                        display_title = name
                        spoken = f"Detected: {name}"
                    elif brand:
                        display_title = f"Product by {brand}"
                        spoken = f"Detected: Product from {brand}"
                    else:
                        display_title = f"Product (Barcode {clean_barcode})"
                        spoken = f"Barcode detected: {clean_barcode}"

                    result = {
                        "found": True,
                        "barcode": clean_barcode,
                        "product_name": name or display_title,
                        "brand": brand,
                        "quantity": qty,
                        "display_name": display_title,
                        "spoken_text": spoken,
                        "source": "Open Food Facts",
                        "attribution": OFF_ATTRIBUTION,
                        "url": f"https://world.openfoodfacts.org/product/{clean_barcode}",
                        "timestamp": time.time()
                    }
                    _BARCODE_CACHE[clean_barcode] = result
                    return result

                # Product not found in Open Food Facts database
                not_found_result = {
                    "found": False,
                    "barcode": clean_barcode,
                    "product_name": f"Barcode {clean_barcode}",
                    "brand": "",
                    "quantity": "",
                    "display_name": f"Barcode {clean_barcode} (Not in database)",
                    "spoken_text": f"Barcode detected: {clean_barcode}. Not found in Open Food Facts",
                    "source": "Open Food Facts",
                    "attribution": OFF_ATTRIBUTION,
                    "url": f"https://world.openfoodfacts.org/product/{clean_barcode}",
                    "timestamp": time.time()
                }
                _BARCODE_CACHE[clean_barcode] = not_found_result
                return not_found_result

    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, Exception) as err:
        # Fallback when offline or connection is refused
        offline_result = {
            "found": False,
            "barcode": clean_barcode,
            "product_name": f"Barcode {clean_barcode}",
            "brand": "",
            "quantity": "",
            "display_name": f"Barcode: {clean_barcode}",
            "spoken_text": f"Barcode detected: {clean_barcode}",
            "source": "Barcode Scanner",
            "attribution": OFF_ATTRIBUTION,
            "url": f"https://world.openfoodfacts.org/product/{clean_barcode}",
            "error": str(err),
            "timestamp": time.time()
        }
        return offline_result


def get_mock_barcode_product(sample_type="garbanzos"):
    """Provides sample Open Food Facts products for simulation and testing."""
    samples = {
        "garbanzos": {
            "found": True,
            "barcode": "8410293012841",
            "product_name": "Garbanzo Cocido Extra",
            "brand": "Luengo",
            "quantity": "570 g",
            "display_name": "Garbanzo Cocido Extra (Luengo)",
            "spoken_text": "Detected: Garbanzo Cocido Extra, Luengo",
            "source": "Open Food Facts",
            "attribution": OFF_ATTRIBUTION,
            "url": "https://world.openfoodfacts.org/product/8410293012841",
            "timestamp": time.time()
        },
        "tomate": {
            "found": True,
            "barcode": "8480000164101",
            "product_name": "Tomate frito con aceite de oliva",
            "brand": "Hacendado",
            "quantity": "350 g",
            "display_name": "Tomate frito con aceite de oliva (Hacendado)",
            "spoken_text": "Detected: Tomate frito con aceite de oliva, Hacendado",
            "source": "Open Food Facts",
            "attribution": OFF_ATTRIBUTION,
            "url": "https://world.openfoodfacts.org/product/8480000164101",
            "timestamp": time.time()
        },
        "nutella": {
            "found": True,
            "barcode": "3017620422003",
            "product_name": "Nutella pâte à tartiner",
            "brand": "Ferrero",
            "quantity": "400 g",
            "display_name": "Nutella pâte à tartiner (Ferrero)",
            "spoken_text": "Detected: Nutella pâte à tartiner, Ferrero",
            "source": "Open Food Facts",
            "attribution": OFF_ATTRIBUTION,
            "url": "https://world.openfoodfacts.org/product/3017620422003",
            "timestamp": time.time()
        }
    }
    return samples.get(sample_type, samples["garbanzos"])
