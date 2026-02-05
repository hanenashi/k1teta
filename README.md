# Pentax K-1 QuickView

A lightweight, browser-based photo viewer for the Pentax K-1 camera. Written in Python, it runs on Windows, Linux, macOS, and Android (via Pydroid 3 or Termux).

This tool acts as a local web server and proxy, allowing you to browse JPEGs directly from the camera's SD card without buggy manufacturer apps.

## Features

* **Fast Preview:** Browses JPEGs directly from the camera (SD1 or SD2).
* **Android "Smart Bind":** Automatically routes traffic through the Wi-Fi interface, fixing the common "Connection Refused" error when Mobile Data is active.
* **Web Interface:** Clean, responsive grid view that works in any browser.
* **Debug Tools:** Built-in connection tester (Ping, Props, Raw List) to diagnose Wi-Fi issues.
* **Single File:** No complex installation required.

## Requirements

* Python 3.x
* `requests` library

## Installation

1.  Clone this repository or download `k1_quickview.py`.
2.  Install the dependency:
    ```bash
    pip install requests
    ```

## Usage

1.  **Turn on your Pentax K-1** and enable Wi-Fi.
2.  **Connect your device** (PC or Phone) to the `PENTAX_xxxxxx` Wi-Fi network.
    * *Android users:* If asked, select **"Stay Connected"** when the OS warns the network has no internet.
3.  Run the script:
    ```bash
    python k1_quickview.py
    ```
4.  Open your web browser and go to:
    `http://127.0.0.1:8787`

## Android Notes (Pydroid 3 / Termux)

This script includes a specific fix for Android's tendency to block local Wi-Fi traffic when 4G/5G is active. It attempts to bind the connection specifically to the Wi-Fi interface.

If you still face connection issues:
1.  Ensure you accepted the "Stay Connected" prompt for the Wi-Fi.
2.  Try turning off Mobile Data temporarily.

## License

MIT License. Free to modify and use.
