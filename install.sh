#!/usr/bin/env bash
set -e

# ANSI Color formatting
BOLD='\033[1m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

TARGET_VERSION=""
INSTALL_TAILSCALE=""

# Parse command line flags
for arg in "$@"; do
    case "$arg" in
        --v1|-1)
            TARGET_VERSION="v1"
            ;;
        --v2|-2)
            TARGET_VERSION="v2"
            ;;
        --tailscale|-t)
            INSTALL_TAILSCALE=true
            ;;
        --no-tailscale)
            INSTALL_TAILSCALE=false
            ;;
        --help|-h)
            echo "Usage: ./install.sh [OPTIONS]"
            echo "Options:"
            echo "  --v2, -2         Install Version 2.0 (Open Food Facts Barcode + ML + RapidOCR) [Default]"
            echo "  --v1, -1         Install Version 1.0 (Classic tested baseline: Edge Impulse ML + RapidOCR)"
            echo "  --tailscale, -t  Install and enable Tailscale VPN"
            echo "  --help, -h       Display this help message"
            exit 0
            ;;
    esac
done

echo -e "${BOLD}${CYAN}==========================================================${NC}"
echo -e "${BOLD}${CYAN}   Installing Pantry Assistant (Arduino UNO Q Dedicated)   ${NC}"
echo -e "${BOLD}${CYAN}==========================================================${NC}\n"

# Interactive prompt if version is not pre-selected via flag
if [ -z "$TARGET_VERSION" ]; then
    if [ -t 0 ]; then
        echo -e "${BOLD}Select version to install:${NC}"
        echo -e "  ${BOLD}1) Version 2.0 (Recommended)${NC} - Barcode (Open Food Facts) + Edge Impulse ML + RapidOCR"
        echo -e "  ${BOLD}2) Version 1.0 (Classic)${NC}     - Original tested code (Edge Impulse ML + RapidOCR)"
        read -r -p "Enter choice [1/2, default: 1]: " ver_response
        case "$ver_response" in
            2|"v1"|"V1")
                TARGET_VERSION="v1"
                ;;
            *)
                TARGET_VERSION="v2"
                ;;
        esac
    else
        TARGET_VERSION="v2"
    fi
fi

# Save selected active version
echo "$TARGET_VERSION" > "${SCRIPT_DIR}/.version"

if [ "$TARGET_VERSION" = "v1" ]; then
    echo -e "${GREEN}✓ Selected: Version 1.0 (Classic tested baseline)${NC}\n"
else
    echo -e "${GREEN}✓ Selected: Version 2.0 (Open Food Facts Barcodes + ML + OCR)${NC}\n"
fi

# Optional Tailscale prompt if not specified via flag
if [ -z "$INSTALL_TAILSCALE" ]; then
    if [ -t 0 ]; then
        read -r -p "Do you want to install Tailscale for remote access? [y/N]: " ts_response
        case "$ts_response" in
            [yY][eE][sS]|[yY])
                INSTALL_TAILSCALE=true
                echo -e "${GREEN}✓ Tailscale will be installed in step [5/5].${NC}\n"
                ;;
            *)
                INSTALL_TAILSCALE=false
                echo -e "${YELLOW}Tailscale installation skipped.${NC}\n"
                ;;
        esac
    else
        INSTALL_TAILSCALE=false
    fi
fi

# 1. System packages
echo -e "\n${BOLD}[1/5] Checking and installing Debian system packages...${NC}"
sudo apt update
if [ "$TARGET_VERSION" = "v1" ]; then
    sudo apt install -y python3-pip python3-opencv python3-pyaudio portaudio19-dev python3-msgpack curl
else
    sudo apt install -y python3-pip python3-opencv python3-pyaudio portaudio19-dev python3-msgpack curl libzbar0
fi

# 2. Python packages
echo -e "\n${BOLD}[2/5] Installing Python dependencies via pip...${NC}"
if [ "$TARGET_VERSION" = "v1" ]; then
    pip install -r "${SCRIPT_DIR}/src/v1/requirements.txt" --break-system-packages
else
    pip install -r "${SCRIPT_DIR}/src/requirements.txt" --break-system-packages
fi

# 3. Model permissions
echo -e "\n${BOLD}[3/5] Checking Edge Impulse model binary...${NC}"
if [ -f "${SCRIPT_DIR}/src/model.eim" ]; then
    chmod +x "${SCRIPT_DIR}/src/model.eim"
    echo -e "${GREEN}✓ Execution permissions granted to src/model.eim${NC}"
else
    echo -e "${YELLOW}[WARN] src/model.eim not found. Make sure to place your model there.${NC}"
fi

# 4. Flash STM32 microcontroller
echo -e "\n${BOLD}[4/5] Setting up STM32 microcontroller firmware...${NC}"

# Check if libraries are already installed to skip slow index downloads
if ! arduino-cli lib list | grep -q "Arduino_Modulino" || ! arduino-cli lib list | grep -q "Arduino_RouterBridge"; then
    echo "Downloading missing Arduino libraries..."
    arduino-cli lib update-index
    arduino-cli lib install "Arduino_Modulino" "Arduino_RouterBridge"
else
    echo -e "${GREEN}✓ Arduino libraries already installed. Skipping download.${NC}"
fi

echo -e "\n${BOLD}${YELLOW}-----------------------------------------------------------------${NC}"
echo -e "${BOLD}${YELLOW} [NOTICE] Compiling Zephyr OS & flashing the STM32 microcontroller...${NC}"
echo -e "${YELLOW} This step can take several minutes.${NC}"
echo -e "${YELLOW} Please DO NOT disconnect or cancel the process.${NC}"
echo -e "${YELLOW} You may not see any output for a few minutes.${NC}"
echo -e "${BOLD}${YELLOW}-----------------------------------------------------------------${NC}\n"

cd "${SCRIPT_DIR}/firmware"

# Compile using all available CPU cores (--jobs 0) to speed up build time
arduino-cli compile --fqbn arduino:zephyr:unoq --jobs 0 -u .

# 5. Tailscale installation (Optional)
if [ "$INSTALL_TAILSCALE" = true ]; then
    echo -e "\n${BOLD}[5/5] Setting up Tailscale VPN...${NC}"
    if ! command -v tailscale &> /dev/null; then
        echo "Installing Tailscale via official installation script..."
        curl -fsSL https://tailscale.com/install.sh | sh
    else
        echo -e "${GREEN}✓ Tailscale is already installed.${NC}"
    fi

    echo "Enabling and starting Tailscale service..."
    sudo systemctl enable --now tailscaled
else
    echo -e "\n${BOLD}[5/5] Skipping Tailscale installation (not selected).${NC}"
fi

echo -e "\n${BOLD}${GREEN}==========================================================${NC}"
if [ "$TARGET_VERSION" = "v1" ]; then
    echo -e "${BOLD}${GREEN}   Version 1.0 (Classic) installed successfully!          ${NC}"
else
    echo -e "${BOLD}${GREEN}   Version 2.0 (Open Food Facts + ML + OCR) installed!    ${NC}"
fi
echo -e "${BOLD}${GREEN}   Launch the assistant with: ./run.sh                    ${NC}"
if command -v tailscale &> /dev/null; then
    echo -e "\n${BOLD}${CYAN}   [Tailscale Remote Access]${NC}"
    echo -e "   You can activate Tailscale anytime with:"
    echo -e "   ${BOLD}sudo tailscale up${NC}"
fi
echo -e "${BOLD}${GREEN}==========================================================${NC}\n"
