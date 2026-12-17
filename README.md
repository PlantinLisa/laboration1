# Lab 1 – API Flag Client

A Python command-line client that requests a short-lived token, verifies it, and exchanges it for a flag. It runs all three API calls in sequence and prints the flag if they succeed.

## Usage

1. Connect to the school's Tailscale network.
2. Open a terminal in the repository folder and run:

   ```bash
   python3 laboration1.py
   ```

3. When prompted, enter the lab server IP (`10.3.10.104`) and port (`3000`).

Requires Python 3.10 or later. No third-party packages are needed.
