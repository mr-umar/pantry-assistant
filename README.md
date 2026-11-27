# Autonomous pantry assistant for low-vision users

![Pantry Assistant](/media/pantry.png)

This is an automated system to recognize pantry items running on the **Arduino UNO Q** dual-brain architecture. It uses a Time-of-Flight hardware sensor on the microcontroller to measure distance, combined with **Open Food Facts barcode reading**, **Edge Impulse AI**, and **RapidOCR text reading** on Debian Linux.

Developed for **[Hackestiu 2026](https://catedrachip.upc.edu/es/hackestiu_2026_democratiza_inteligencia_artificial/)** (Càtedra CHIP UPC & Qualcomm).

---

## Authors

* **Lluis Vidal** ([@Lluisvidal89](https://github.com/Lluisvidal89))
* **Umar Mohammad** ([@mr-umar](https://github.com/mr-umar))

---

## Quick Start (One-Liner Installation)

### Version 2.0 (Recommended: Open Food Facts + ML + OCR)

Run this command in your Arduino UNO Q terminal to clone the repository, install all dependencies, and flash the STM32 microcontroller:

```bash
git clone https://github.com/mr-umar/pantry-assistant.git && cd pantry-assistant && chmod +x install.sh run.sh src/model.eim && ./install.sh
```

### Version 1.0 (Classic Tested Baseline: Edge Impulse ML + RapidOCR)

If you wish to install the original tested and proven Version 1.0 without the barcode scanner:

```bash
git clone https://github.com/mr-umar/pantry-assistant.git && cd pantry-assistant && chmod +x install.sh run.sh src/model.eim && ./install.sh --v1
```

Once installed, start the system:

```bash
./run.sh
```

Open a web browser on any device connected to the same local network:

```text
http://<ARDUINO_UNO_Q_IP>:5000
```

---

## Demo

Click to watch:

[![Demo Hackestiu](https://img.youtube.com/vi/OMCTbtRUUI4/maxresdefault.jpg)](https://www.youtube.com/watch?v=OMCTbtRUUI4)

## System Architecture

This assistant helps people with low vision identify grocery packages (like canned chickpeas or tomato sauce). In Version 2.0, the assistant supports three recognition options with real-time browser speech readout:

```text
+-------------------------------------------------------------------------------+
|                                Arduino UNO Q                                  |
|                                                                               |
|  +---------------------------+       +-------------------------------------+  |
|  |     STM32U585 (MCU)       |       |     Qualcomm Dragonwing QRB2210     |  |
|  |                           |       |            (Debian Linux)           |  |
|  |  - Modulino Distance      |       |                                     |  |
|  |                           |  RPC  |  - UNIX Socket Bridge Client        |  |
|  |  - Arduino_RouterBridge   | ----> |  - Stability Filter (25-50 cm)      |  |
|  |    service provider       |       |  - Barcode + Open Food Facts (V2)   |  |
|  +---------------------------+       |  - Edge Impulse Model (.eim)        |  |
|                                      |  - Fallback RapidOCR Engine         |  |
|                                      |  - Web UI & Speech Telemetry        |  |
|                                      +-------------------------------------+  |
+-------------------------------------------------------------------------------+
```

### 1. Dual-Core Hardware Integration

* **Microcontroller (STM32U585)**: Checks the **Arduino Modulino Distance** sensor on the physical Qwiic port (`Wire1` / I2C4 bus) and exposes an RPC method (`get_distance`) via `Arduino_RouterBridge`.
* **Microprocessor (Qualcomm Dragonwing)**: Queries distance directly through `/var/run/arduino-router.sock` using standard MessagePack-RPC.

### 2. Distance & Stability Filter

The camera analysis triggers automatically when a product is held steady between **25 and 50 cm** (250 mm to 500 mm) from the sensor for 1 second (10 consecutive consistent samples).

### 3. Multi-Pipeline Recognition Architecture

* **Barcode Scanner & Open Food Facts (Version 2.0)**: Reads packaging barcodes (EAN-13, EAN-8, UPC-A, Code 128) directly from the camera feed and looks up the official product title and brand on [Open Food Facts](https://world.openfoodfacts.org/). Scanned items are cached in memory for zero-delay repeated queries.
* **Edge Impulse Machine Learning Model**: Standalone YOLO-Pro binary (`src/model.eim`) running on-device to classify products visually by shape and label.
* **Fallback RapidOCR Text Engine**: Reads nutritional and brand text directly on packaging when barcodes are obscured or model confidence is below 80%.

You can choose your preferred pipeline in the web interface or CLI:
* **Smart Auto (`auto`)**: Barcode check &rarr; Edge Impulse ML model &rarr; RapidOCR fallback.
* **Barcode (`barcode`)**: Dedicated Open Food Facts barcode scanning.
* **Model (`model`)**: Classic V1 machine learning with RapidOCR fallback.
* **OCR (`ocr`)**: RapidOCR text reader.

### Edge Impulse Machine Learning Pipeline
- **Edge Impulse Project:** [Pantry Detector](https://studio.edgeimpulse.com/studio/1106136)
- **Model Architecture:** YOLO-Pro (Float32 unoptimized for ARM Cortex-A)
- **Dataset:** 220+ images [automatically labeled with Gemini 3.5 Flash Lite](/Labelling/)
- **Deployment:** Compiled standalone `.eim` binary targeting Arduino UNO Q

---

## Open Food Facts Integration & Attribution

Version 2.0 integrates product information from **[Open Food Facts](https://world.openfoodfacts.org/)**, a non-profit collaborative database of food products worldwide.

* **Database License:** The Open Food Facts database is available under the **[Open Database License (ODbL) v1.0](https://opendatacommons.org/licenses/odbl/1-0/)**.
* **Contents License:** Individual database contents are covered by the **[Database Contents License (DbCL) v1.0](https://opendatacommons.org/licenses/dbcl/1-0/)**.
* **Attribution:** Product data &copy; Open Food Facts contributors.
* **Network & Caching Policy:** API queries use compliant User-Agent headers (`PantryAssistant/2.0`) and store lookups in an in-memory cache to minimize network traffic and enable instant repeat lookups.

---

## Hardware Bill of Materials

* **Arduino UNO Q** (2GB or 4GB)*
* **Arduino Modulino Distance** (ABX00102)
* **10cm Qwiic cable**
* **Any USB Webcam** (1080p compatible)**
* **USB Type-C Power Supply** - **USB-C Hub for power and camera**

* The 2GB version of the UNO Q is sufficient for this project.
 
**We used the provided Logitech Brio 105 with manual focus set for our needs. You can adjust the focus of your webcam by turning the lens ring, as shown in the following image:

![Webcam Focus](/media/lens_adjust.gif)

Logitech adds glue to the ring, but you can remove it easily with isopropyl alcohol :) 

---

## Manual Step-by-Step Setup

If you prefer to run each step manually instead of using `install.sh`:

### 1. Install Debian packages

For Version 2.0 (with barcode reader):
```bash
sudo apt update
sudo apt install -y python3-pip python3-opencv python3-pyaudio portaudio19-dev python3-msgpack curl libzbar0
```

*(For Version 1.0, omit `libzbar0`).*

### 2. Install Python dependencies

For Version 2.0:
```bash
pip install -r src/requirements.txt --break-system-packages
```

For Version 1.0:
```bash
pip install -r src/requirements-v1.txt --break-system-packages
```

### 3. Flash the STM32 firmware

```bash
arduino-cli lib update-index
arduino-cli lib install "Arduino_Modulino" "Arduino_RouterBridge"
cd firmware
arduino-cli compile --fqbn arduino:zephyr:unoq -u .
cd ..
```

### 4. Set permissions and run

```bash
chmod +x src/model.eim run.sh
./run.sh
```

To run in a specific mode from the command line:
```bash
./run.sh --mode barcode   # Dedicated barcode reader
./run.sh --v1             # Classic V1 model + OCR mode
```

### 5. (Optional) Remote Access with Tailscale

If you want to connect to the assistant from a device outside your local network:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

---

## 3D Case

Check the `3D/` folder for STL 3D printable chassis designs (including the redesigned support-free `3D/Mk2/` enclosure).

---

## AI Assistance Disclaimer
Parts of the code and documentation in this repository were generated or refined with the assistance of AI tools. All AI-generated logic has been reviewed, tested, and modified by the authors to ensure it meets the specific hardware and software requirements of this project.

## License

Developed for the **Hackestiu 2026** competition.
* Source code is licensed under the **MIT License**.
* Food packaging product data is provided by **[Open Food Facts](https://world.openfoodfacts.org/)** under the **[Open Database License (ODbL) v1.0](https://opendatacommons.org/licenses/odbl/1-0/)**.

---

*The Mk II 3D case design was created with the assistance of AI.*
