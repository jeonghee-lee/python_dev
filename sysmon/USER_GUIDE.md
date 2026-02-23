# SysMon — User Guide

A beginner-friendly guide to running and using the System Utilization Monitor.

---

## Table of Contents

1. [What Is SysMon?](#1-what-is-sysmon)
2. [Requirements](#2-requirements)
3. [Installation](#3-installation)
4. [Starting the Dashboard](#4-starting-the-dashboard)
5. [Understanding the Dashboard](#5-understanding-the-dashboard)
6. [Stopping the Server](#6-stopping-the-server)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. What Is SysMon?

SysMon is a lightweight web dashboard that shows you **live statistics** about your computer's health, including:

- How hard your CPU is working
- How much memory (RAM) is in use
- How full your hard drive is
- How fast data is moving over your network
- Which programs are using the most CPU right now

It runs entirely on your own machine — no internet connection required, no account needed.

---

## 2. Requirements

| Requirement | Minimum version | How to check |
|---|---|---|
| Python | 3.7+ | `python3 --version` |
| pip | any recent | `pip3 --version` |
| A web browser | any modern browser | — |

> **What is Python?** Python is a programming language. It is what runs the server that powers this dashboard. Most Linux and macOS systems come with it pre-installed.

---

## 3. Installation

Open a terminal and run these two commands once:

```bash
# 1. Go to the project folder
cd ~/sysmon

# 2. Install the one required library (psutil reads system data)
pip install psutil --user
```

You only need to do this once. After that the tool is ready to use any time.

---

## 4. Starting the Dashboard

```bash
python3 ~/sysmon/server.py
```

You will see:

```
SysMon running at http://localhost:8765
Press Ctrl+C to stop.
```

Your **web browser will open automatically** to the dashboard. If it does not open, manually go to:

```
http://localhost:8765
```

The dashboard **updates itself every 2 seconds** — you do not need to refresh the page.

---

## 5. Understanding the Dashboard

### 5.1 Status Indicator (top-right)

| State | Meaning |
|---|---|
| Green pulsing dot + "Live" | Server is running, data is fresh |
| Red dot + "Error: …" | Server stopped or network issue |

### 5.2 CPU Usage Card

```
⚙ CPU Usage
  42.3%
  8 logical cores
  [=====>        ]
```

- The **large number** is the percentage of CPU power currently in use across all cores combined.
- The **bar** fills from left to right. Color tells you severity:
  - Green — below 50% (normal)
  - Yellow — 50–80% (moderate load)
  - Red — above 80% (high load, computer may feel slow)

### 5.3 Memory Card

```
💾 Memory
  61.5%
  9.8 GB / 16.0 GB
  [========>     ]
```

- Shows how much RAM is currently occupied out of your total.
- RAM is short-term working space — programs store data here while they run.
- High memory use (red) can cause your computer to slow down or swap to disk.

### 5.4 Disk Card

```
💿 Disk ( / )
  35.2%
  211 GB / 500 GB
  [====>         ]
```

- How full your main storage drive is (the root `/` partition on Linux/macOS).
- This does **not** change quickly — it only updates when files are written or deleted.

### 5.5 Network I/O Card

```
🌐 Network I/O
↑ Upload     1.2 KB/s      Total: 45.3 MB
↓ Download   320.4 KB/s    Total: 1.2 GB
```

- **Upload (↑)** — data leaving your computer (sending emails, video calls, cloud sync).
- **Download (↓)** — data arriving at your computer (streaming video, web browsing).
- **Rate** (KB/s, MB/s) — how fast right now.
- **Total** — cumulative since the system last booted.

### 5.6 Per-Core Usage

A grid of vertical bars — one per CPU core. Useful for seeing if one core is maxed out while others are idle (common with single-threaded programs).

### 5.7 Top Processes Table

| Column | Meaning |
|---|---|
| PID | Process ID — a unique number the OS assigns to each running program |
| Name | Program name |
| CPU% | Percentage of one CPU core this program is using right now |
| Mem% | Percentage of total RAM this program is using |

The list is sorted by CPU%, highest first, and shows the top 10 processes.

---

## 6. Stopping the Server

In the terminal where SysMon is running, press:

```
Ctrl + C
```

You will see `Shutting down…` and the program exits cleanly. The browser tab will stop receiving updates.

---

## 7. Troubleshooting

### "ModuleNotFoundError: No module named 'psutil'"

You skipped the install step. Run:

```bash
pip install psutil --user
```

### "Address already in use"

Another process is using port 8765. Either:

- Find and stop the other process: `lsof -i :8765`
- Or kill it: `kill $(lsof -t -i :8765)`

### Browser did not open automatically

Manually navigate to `http://localhost:8765` in any browser.

### Dashboard shows "Error" in the status indicator

The browser tab lost connection to the server. Check that the terminal still shows `SysMon running at …`. If the server crashed, restart it with `python3 ~/sysmon/server.py`.

### Numbers seem wrong or frozen

The dashboard polls every 2 seconds. If CPU shows 0% for several cycles, the system may genuinely be idle — that is normal.
