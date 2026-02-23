# SysMon — Technical Architecture

A beginner-friendly explanation of how the system monitoring dashboard works under the hood.

---

## Table of Contents

1. [Big Picture Overview](#1-big-picture-overview)
2. [Project Structure](#2-project-structure)
3. [How the Pieces Fit Together](#3-how-the-pieces-fit-together)
4. [Backend: server.py](#4-backend-serverpy)
   - 4.1 [Entry Point — main()](#41-entry-point--main)
   - 4.2 [HTTP Server — Handler class](#42-http-server--handler-class)
   - 4.3 [Metrics Collection — get_metrics()](#43-metrics-collection--get_metrics)
5. [Frontend: Embedded HTML + JavaScript](#5-frontend-embedded-html--javascript)
   - 5.1 [HTML Structure](#51-html-structure)
   - 5.2 [CSS Styling](#52-css-styling)
   - 5.3 [JavaScript — The Data Loop](#53-javascript--the-data-loop)
6. [Data Flow Diagram](#6-data-flow-diagram)
7. [Key Concepts Explained](#7-key-concepts-explained)
8. [Design Decisions](#8-design-decisions)

---

## 1. Big Picture Overview

SysMon follows a classic **client-server architecture**:

```
Your Computer
┌─────────────────────────────────────────────────────┐
│                                                     │
│  ┌─────────────────┐         ┌────────────────────┐ │
│  │  Python Server  │◄───────►│   Web Browser      │ │
│  │  (server.py)    │  HTTP   │   (the "client")   │ │
│  │                 │         │                    │ │
│  │  Reads system   │         │  Displays the UI   │ │
│  │  stats via      │         │  Polls for new     │ │
│  │  psutil         │         │  data every 2s     │ │
│  └─────────────────┘         └────────────────────┘ │
│                                                     │
└─────────────────────────────────────────────────────┘
```

Both the server and the browser run on **the same machine** — no external network is involved.

---

## 2. Project Structure

```
~/sysmon/
├── server.py          # The entire application — server + embedded UI
├── requirements.txt   # Lists the one external library needed (psutil)
├── USER_GUIDE.md      # How to use the app
└── ARCHITECTURE.md    # This file
```

Everything lives in a single Python file (`server.py`). There are no separate HTML files because the HTML is stored as a string inside the Python code — this makes the project self-contained and easy to run.

---

## 3. How the Pieces Fit Together

Here is the sequence of events from the moment you run the script to the moment you see live data:

```
Step 1:  python3 server.py
           │
           ▼
Step 2:  main() runs
           │
           ├─► Creates HTTPServer on localhost:8765
           │
           ├─► Registers Ctrl+C handler (SIGINT/SIGTERM)
           │
           └─► Opens browser in a background thread after 0.8s delay
                   │
                   ▼
Step 3:  Browser loads http://localhost:8765/
           │
           ▼
Step 4:  Handler._serve_html() responds with the HTML string
           │
           ▼
Step 5:  Browser renders the page and JavaScript starts running
           │
           ▼
Step 6:  JavaScript calls fetch('/metrics') every 2 seconds
           │
           ▼
Step 7:  Handler._serve_metrics() calls get_metrics()
         → reads CPU, memory, disk, network, processes via psutil
         → returns JSON like:
           {
             "cpu": { "percent": 42.3, "per_cpu": [...], "count": 8 },
             "memory": { "total": ..., "used": ..., "percent": 61.5 },
             "disk": { ... },
             "network": { "bytes_sent": ..., "bytes_recv": ... },
             "processes": [ { "pid": ..., "name": ..., ... }, ... ]
           }
           │
           ▼
Step 8:  JavaScript updates the DOM (page elements) with new values
         → bars animate, numbers update, colors change
           │
           ▼
Step 9:  Wait 2 seconds → Go back to Step 6
```

---

## 4. Backend: server.py

### 4.1 Entry Point — `main()`

**Location:** `server.py:612`

```python
def main():
    server = HTTPServer((HOST, PORT), Handler)
    ...
    threading.Thread(target=_open_browser, daemon=True).start()
    server.serve_forever()
```

| Line | What it does |
|---|---|
| `HTTPServer((HOST, PORT), Handler)` | Creates a socket listening on `localhost:8765`. Every incoming request is routed to `Handler`. |
| `signal.signal(signal.SIGINT, _shutdown)` | Registers a function to run when you press Ctrl+C — so the server shuts down cleanly instead of crashing. |
| `threading.Thread(target=_open_browser)` | Opens the browser on a separate thread so it does not block the server from starting. |
| `server.serve_forever()` | Enters an infinite loop, handling HTTP requests until told to stop. |

> **What is a thread?** A thread is like a second worker running code at the same time as the first. Here, one thread runs the server loop and another opens the browser — both happening concurrently.

---

### 4.2 HTTP Server — `Handler` class

**Location:** `server.py:573`

```python
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/metrics':
            self._serve_metrics()
        elif self.path in ('/', '/index.html'):
            self._serve_html()
        else:
            self.send_error(404, 'Not found')
```

`Handler` inherits from Python's built-in `BaseHTTPRequestHandler`. You only need to implement `do_GET` to handle `GET` requests.

**Route table:**

| URL path | Handler method | Response |
|---|---|---|
| `/` | `_serve_html()` | The full HTML page (text/html) |
| `/index.html` | `_serve_html()` | Same as above |
| `/metrics` | `_serve_metrics()` | Live stats as JSON (application/json) |
| anything else | built-in | 404 Not Found |

**How `_serve_metrics` works** (`server.py:586`):

1. Calls `get_metrics()` → gets a Python dictionary
2. Converts it to a JSON string with `json.dumps()`
3. Writes HTTP response headers (status 200, content type, no caching)
4. Sends the JSON bytes to the browser

**Why `Cache-Control: no-cache`?** Without this, the browser might return a cached (old) response instead of asking the server for fresh data.

---

### 4.3 Metrics Collection — `get_metrics()`

**Location:** `server.py:520`

This function uses the `psutil` library to read system information:

```python
def get_metrics():
    cpu_pct = psutil.cpu_percent(interval=0.1)   # overall CPU %
    per_cpu = psutil.cpu_percent(percpu=True)     # per-core CPU %
    vm      = psutil.virtual_memory()             # RAM stats
    disk    = psutil.disk_usage('/')              # disk stats for root
    net     = psutil.net_io_counters()            # network byte counters
    ...
```

**What each psutil call returns:**

| Call | Returns |
|---|---|
| `cpu_percent(interval=0.1)` | Overall CPU usage %. The `interval` causes a 0.1s measurement window for accuracy. |
| `cpu_percent(percpu=True)` | A list — one value per logical CPU core. |
| `virtual_memory()` | Object with `.total`, `.used`, `.available`, `.percent` |
| `disk_usage('/')` | Object with `.total`, `.used`, `.free`, `.percent` for the root partition |
| `net_io_counters()` | Cumulative bytes sent and received since boot |

**Process collection** (`server.py:529`):

```python
for p in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
    try:
        procs.append(p.info)
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass
```

`process_iter` walks every running process. The `try/except` is necessary because processes can disappear between the iteration and the data read — this is normal and safe to ignore.

---

## 5. Frontend: Embedded HTML + JavaScript

The entire UI lives in the `HTML` string constant at the top of `server.py` (`server.py:24`). It is a complete, self-contained web page with three sections:

### 5.1 HTML Structure

```
<body>
  <header>           ← Title ("SysMon") + live status dot
  <div class="grid"> ← 4 summary cards (CPU, Memory, Disk, Network)
  <div class="grid-full">
    ├── Per-core CPU bar chart
    └── Top processes table
  <div id="ts">      ← "Last updated: HH:MM:SS"
  <script>           ← All JavaScript
```

The layout uses **CSS Grid** — a modern browser feature that automatically arranges cards into columns based on screen width (responsive design).

### 5.2 CSS Styling

**CSS custom properties (variables)** are defined at the top (`server.py:35`):

```css
:root {
  --bg:      #0f0f1a;   /* page background — very dark blue */
  --surface: #1a1a2e;   /* card background — slightly lighter */
  --green:   #4ade80;   /* low usage color */
  --yellow:  #fbbf24;   /* moderate usage color */
  --red:     #f87171;   /* high usage color */
  ...
}
```

Using variables means colors only need to be changed in one place.

**Progress bars use CSS transitions** (`server.py:156`):

```css
.bar {
  transition: width 0.6s cubic-bezier(0.4, 0, 0.2, 1),
              background 0.4s;
}
```

This makes bars animate smoothly when values change rather than jumping instantly.

### 5.3 JavaScript — The Data Loop

**Location:** `server.py:353`

The JavaScript is the "brain" of the UI. Its job is simple:

```
Every 2 seconds:
  1. Ask the server for new data  (fetch '/metrics')
  2. Parse the JSON response
  3. Update every element on the page
```

**The fetch function** (`server.py:441`):

```javascript
async function fetch_metrics() {
    const resp = await fetch('/metrics');   // HTTP GET request to our server
    const d    = await resp.json();         // parse JSON into a JS object

    // Update CPU card
    document.getElementById('cpu-pct').textContent = d.cpu.percent.toFixed(1) + '%';
    set_bar(document.getElementById('cpu-bar'), d.cpu.percent);
    ...
}

fetch_metrics();                    // run once immediately on page load
setInterval(fetch_metrics, 2000);   // then repeat every 2000ms = 2 seconds
```

**Network rate calculation** (`server.py:473`):

The `/metrics` endpoint returns *cumulative* byte totals (e.g. "5 GB sent since boot"), not a rate. The JavaScript computes the rate by comparing two consecutive samples:

```
rate = (current_bytes - previous_bytes) / elapsed_seconds
```

This is why the network rate shows `0 B/s` on the very first load — there is no previous sample yet to compare against.

**Color coding helper** (`server.py:375`):

```javascript
function color_for(pct) {
    if (pct >= 80) return 'var(--red)';
    if (pct >= 50) return 'var(--yellow)';
    return 'var(--green)';
}
```

This single function is reused for all metrics — CPU, memory, disk, and per-core bars.

---

## 6. Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│  Operating System Kernel                                        │
│  (CPU scheduler, memory manager, disk driver, network stack)   │
└────────────────────────┬────────────────────────────────────────┘
                         │  reads via /proc, /sys (Linux)
                         ▼
┌────────────────────────────────────────────────────────────────┐
│  psutil library                                                │
│  Provides a clean Python API to OS-level statistics           │
└────────────────────────┬───────────────────────────────────────┘
                         │  Python function calls
                         ▼
┌────────────────────────────────────────────────────────────────┐
│  get_metrics()  in server.py                                   │
│  Assembles psutil data into a Python dict                      │
└────────────────────────┬───────────────────────────────────────┘
                         │  json.dumps()
                         ▼
┌────────────────────────────────────────────────────────────────┐
│  Handler._serve_metrics()                                      │
│  Sends JSON over HTTP to the browser                           │
└────────────────────────┬───────────────────────────────────────┘
                         │  HTTP response body
                         ▼
┌────────────────────────────────────────────────────────────────┐
│  Browser — fetch('/metrics')                                   │
│  Parses JSON, calls update functions                           │
└────────────────────────┬───────────────────────────────────────┘
                         │  DOM manipulation
                         ▼
┌────────────────────────────────────────────────────────────────┐
│  Rendered Dashboard (what you see on screen)                   │
│  Numbers, bars, colors updated every 2 seconds                │
└────────────────────────────────────────────────────────────────┘
```

---

## 7. Key Concepts Explained

### HTTP (HyperText Transfer Protocol)
The language browsers and servers use to talk to each other. A browser sends a **request** (e.g. "GET /metrics") and the server sends a **response** (e.g. JSON data with status 200 OK).

### JSON (JavaScript Object Notation)
A text format for representing structured data. Example:
```json
{ "cpu": { "percent": 42.3 }, "memory": { "percent": 61.5 } }
```
It is easy for both Python (`json.dumps()`) and JavaScript (`resp.json()`) to read and write.

### localhost
A special hostname that always refers to your own computer. `http://localhost:8765` means "connect to port 8765 on this machine". It never goes over the internet.

### Port
A number that identifies a specific service on a machine. Like apartment numbers in a building — `localhost` is the building, `8765` is the apartment. The browser connects to the right apartment (service) using this number.

### DOM (Document Object Model)
The browser's internal representation of the HTML page as a tree of objects. JavaScript can change any element by calling `document.getElementById('cpu-pct').textContent = '42%'` — the browser immediately redraws that part of the screen.

### Daemon thread
A background thread marked as a "daemon" (`daemon=True`). Python automatically kills daemon threads when the main program exits, so they do not prevent the program from stopping cleanly.

---

## 8. Design Decisions

| Decision | Rationale |
|---|---|
| **Single file** (`server.py` only) | No build step, no config files, no extra dependencies. `python3 server.py` is all you need. |
| **stdlib HTTP server** (no Flask/FastAPI) | Keeps the dependency list to just `psutil`. Fewer things to install = fewer things that can go wrong. |
| **Polling every 2 seconds** (not WebSockets) | Simple to implement. WebSockets would be lower latency but require more complex server code and are overkill for this use case. |
| **Client-side rate calculation** | The server returns raw byte totals. Rate = delta/time is computed in the browser, avoiding state management on the server. |
| **Embedded HTML** | Makes the project fully portable — copy one file anywhere and it runs. No path issues with separate HTML/CSS/JS files. |
| **`psutil.process_iter` with try/except** | Processes are volatile. A process that existed at the start of the loop may be gone by the time we read it. The exception handling makes this robust. |
