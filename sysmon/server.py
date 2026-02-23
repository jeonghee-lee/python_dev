#!/usr/bin/env python3
"""
System Utilization Monitoring Dashboard
Serves a web UI at http://localhost:8765
"""

import json
import os
import signal
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import psutil

PORT = 8765
HOST = "localhost"

# ---------------------------------------------------------------------------
# Embedded HTML dashboard
# ---------------------------------------------------------------------------
HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SysMon &mdash; System Monitor</title>
  <style>
    /* ── Reset & base ───────────────────────────────────────────────────── */
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    :root {
      --bg:        #0f0f1a;
      --surface:   #1a1a2e;
      --surface2:  #16213e;
      --border:    #2a2a4a;
      --accent:    #7c6ff7;
      --text:      #e0e0f0;
      --subtext:   #888aaa;
      --green:     #4ade80;
      --yellow:    #fbbf24;
      --red:       #f87171;
      --blue:      #60a5fa;
      --radius:    12px;
      --gap:       18px;
    }

    body {
      background: var(--bg);
      color: var(--text);
      font-family: 'Segoe UI', system-ui, sans-serif;
      font-size: 14px;
      line-height: 1.5;
      min-height: 100vh;
      padding: var(--gap);
    }

    /* ── Header ─────────────────────────────────────────────────────────── */
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: var(--gap);
      padding: 14px 20px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
    }
    header h1 {
      font-size: 1.4rem;
      font-weight: 700;
      letter-spacing: 0.04em;
      color: var(--accent);
    }
    header h1 span { color: var(--text); }
    #status {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 0.8rem;
      color: var(--subtext);
    }
    #dot {
      width: 8px; height: 8px;
      border-radius: 50%;
      background: var(--green);
      box-shadow: 0 0 6px var(--green);
      animation: pulse 2s infinite;
    }
    @keyframes pulse {
      0%, 100% { opacity: 1; }
      50%       { opacity: 0.4; }
    }

    /* ── Grid layout ────────────────────────────────────────────────────── */
    .grid {
      display: grid;
      gap: var(--gap);
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
    }
    .grid-full {
      display: grid;
      gap: var(--gap);
      grid-template-columns: 1fr 1fr;
      margin-top: var(--gap);
    }
    @media (max-width: 700px) {
      .grid-full { grid-template-columns: 1fr; }
    }

    /* ── Card ───────────────────────────────────────────────────────────── */
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px;
    }
    .card-title {
      font-size: 0.7rem;
      font-weight: 700;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--subtext);
      margin-bottom: 14px;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .card-title .icon { font-size: 0.9rem; }
    .big-value {
      font-size: 2.8rem;
      font-weight: 800;
      line-height: 1;
      margin-bottom: 10px;
      transition: color 0.4s;
    }
    .sub-value {
      font-size: 0.75rem;
      color: var(--subtext);
      margin-bottom: 12px;
    }

    /* ── Progress bar ───────────────────────────────────────────────────── */
    .bar-wrap {
      background: var(--border);
      border-radius: 100px;
      height: 8px;
      overflow: hidden;
      margin-bottom: 6px;
    }
    .bar {
      height: 100%;
      border-radius: 100px;
      transition: width 0.6s cubic-bezier(0.4, 0, 0.2, 1),
                  background 0.4s;
    }
    .bar.green  { background: linear-gradient(90deg, #22c55e, #4ade80); }
    .bar.yellow { background: linear-gradient(90deg, #d97706, #fbbf24); }
    .bar.red    { background: linear-gradient(90deg, #dc2626, #f87171);
                  box-shadow: 0 0 8px #f8717155; }

    /* ── Per-CPU grid ───────────────────────────────────────────────────── */
    #cpu-cores {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(52px, 1fr));
      gap: 8px;
      margin-top: 4px;
    }
    .core-cell {
      background: var(--surface2);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 6px 4px;
      text-align: center;
    }
    .core-label {
      font-size: 0.6rem;
      color: var(--subtext);
      margin-bottom: 4px;
    }
    .core-bar-wrap {
      width: 100%;
      height: 40px;
      background: var(--border);
      border-radius: 4px;
      overflow: hidden;
      display: flex;
      align-items: flex-end;
    }
    .core-bar {
      width: 100%;
      border-radius: 4px;
      transition: height 0.6s cubic-bezier(0.4, 0, 0.2, 1),
                  background 0.4s;
    }
    .core-val {
      font-size: 0.62rem;
      margin-top: 3px;
      font-weight: 600;
    }

    /* ── Network ────────────────────────────────────────────────────────── */
    .net-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 8px 0;
      border-bottom: 1px solid var(--border);
    }
    .net-row:last-child { border-bottom: none; }
    .net-label { color: var(--subtext); font-size: 0.8rem; }
    .net-val   { font-weight: 700; font-size: 1rem; }
    .net-total { font-size: 0.72rem; color: var(--subtext); margin-top: 2px; text-align: right; }

    /* ── Process table ──────────────────────────────────────────────────── */
    .proc-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.78rem;
    }
    .proc-table th {
      text-align: left;
      color: var(--subtext);
      font-weight: 600;
      font-size: 0.68rem;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      padding: 0 6px 8px;
      border-bottom: 1px solid var(--border);
    }
    .proc-table td {
      padding: 6px 6px;
      border-bottom: 1px solid #1e1e38;
      vertical-align: middle;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      max-width: 180px;
    }
    .proc-table tr:last-child td { border-bottom: none; }
    .proc-table tr:hover td { background: var(--surface2); }
    .pid  { color: var(--subtext); }
    .pbar-wrap {
      background: var(--border);
      border-radius: 100px;
      height: 5px;
      width: 60px;
      overflow: hidden;
      display: inline-block;
      vertical-align: middle;
      margin-left: 4px;
    }
    .pbar {
      height: 100%;
      border-radius: 100px;
      background: var(--accent);
      transition: width 0.5s;
    }

    /* ── Timestamp ──────────────────────────────────────────────────────── */
    #ts { text-align: center; color: var(--subtext); font-size: 0.72rem; margin-top: var(--gap); }
  </style>
</head>
<body>

<header>
  <h1>Sys<span>Mon</span></h1>
  <div id="status">
    <div id="dot"></div>
    <span id="status-text">Connecting&hellip;</span>
  </div>
</header>

<!-- ── Top summary cards ──────────────────────────────────────────────── -->
<div class="grid">

  <!-- CPU -->
  <div class="card">
    <div class="card-title"><span class="icon">&#x2699;</span> CPU Usage</div>
    <div class="big-value" id="cpu-pct">—</div>
    <div class="sub-value" id="cpu-sub">Loading…</div>
    <div class="bar-wrap"><div class="bar" id="cpu-bar" style="width:0%"></div></div>
  </div>

  <!-- Memory -->
  <div class="card">
    <div class="card-title"><span class="icon">&#x1F4BE;</span> Memory</div>
    <div class="big-value" id="mem-pct">—</div>
    <div class="sub-value" id="mem-sub">Loading…</div>
    <div class="bar-wrap"><div class="bar" id="mem-bar" style="width:0%"></div></div>
  </div>

  <!-- Disk -->
  <div class="card">
    <div class="card-title"><span class="icon">&#x1F4BF;</span> Disk ( / )</div>
    <div class="big-value" id="disk-pct">—</div>
    <div class="sub-value" id="disk-sub">Loading…</div>
    <div class="bar-wrap"><div class="bar" id="disk-bar" style="width:0%"></div></div>
  </div>

  <!-- Network -->
  <div class="card">
    <div class="card-title"><span class="icon">&#x1F310;</span> Network I/O</div>
    <div class="net-row">
      <span class="net-label">&#x2191; Upload</span>
      <div>
        <div class="net-val" id="net-up">—</div>
        <div class="net-total" id="net-up-total"></div>
      </div>
    </div>
    <div class="net-row">
      <span class="net-label">&#x2193; Download</span>
      <div>
        <div class="net-val" id="net-dn">—</div>
        <div class="net-total" id="net-dn-total"></div>
      </div>
    </div>
  </div>

</div>

<!-- ── Per-core + Process table ──────────────────────────────────────── -->
<div class="grid-full">

  <!-- Per-CPU cores -->
  <div class="card">
    <div class="card-title"><span class="icon">&#x26A1;</span> Per-Core Usage</div>
    <div id="cpu-cores"></div>
  </div>

  <!-- Top processes -->
  <div class="card">
    <div class="card-title"><span class="icon">&#x1F4CA;</span> Top Processes (CPU)</div>
    <table class="proc-table">
      <thead>
        <tr>
          <th>PID</th>
          <th>Name</th>
          <th>CPU%</th>
          <th>Mem%</th>
        </tr>
      </thead>
      <tbody id="proc-body"></tbody>
    </table>
  </div>

</div>

<div id="ts">Last updated: —</div>

<script>
  // ── Helpers ──────────────────────────────────────────────────────────────
  function fmt_bytes(bytes) {
    if (bytes === null || bytes === undefined) return '—';
    const units = ['B', 'KB', 'MB', 'GB', 'TB'];
    let i = 0;
    let val = bytes;
    while (val >= 1024 && i < units.length - 1) { val /= 1024; i++; }
    return val.toFixed(i === 0 ? 0 : 1) + ' ' + units[i];
  }

  function fmt_rate(bps) {
    if (bps === null || bps === undefined || bps < 0) return '0 B/s';
    return fmt_bytes(bps) + '/s';
  }

  function bar_class(pct) {
    if (pct >= 80) return 'red';
    if (pct >= 50) return 'yellow';
    return 'green';
  }

  function color_for(pct) {
    if (pct >= 80) return 'var(--red)';
    if (pct >= 50) return 'var(--yellow)';
    return 'var(--green)';
  }

  function set_bar(bar_el, pct) {
    bar_el.style.width = Math.min(pct, 100).toFixed(1) + '%';
    bar_el.className = 'bar ' + bar_class(pct);
  }

  // ── State for computing rates ─────────────────────────────────────────
  let prev = null;
  let prev_ts = null;

  // ── Core cells cache ─────────────────────────────────────────────────
  let core_cells = [];

  function ensure_cores(n) {
    const container = document.getElementById('cpu-cores');
    while (core_cells.length < n) {
      const idx = core_cells.length;
      const cell = document.createElement('div');
      cell.className = 'core-cell';
      cell.innerHTML =
        '<div class="core-label">C' + idx + '</div>' +
        '<div class="core-bar-wrap"><div class="core-bar" style="height:0%"></div></div>' +
        '<div class="core-val">0%</div>';
      container.appendChild(cell);
      core_cells.push(cell);
    }
  }

  function update_cores(per_cpu) {
    ensure_cores(per_cpu.length);
    per_cpu.forEach(function(pct, i) {
      const cell  = core_cells[i];
      const bar   = cell.querySelector('.core-bar');
      const label = cell.querySelector('.core-val');
      const h = Math.max(2, Math.min(pct, 100)).toFixed(1);
      bar.style.height     = h + '%';
      bar.style.background = color_for(pct);
      label.textContent    = pct.toFixed(0) + '%';
      label.style.color    = color_for(pct);
    });
  }

  // ── Process table ────────────────────────────────────────────────────
  function update_procs(procs) {
    const tbody = document.getElementById('proc-body');
    tbody.innerHTML = '';
    procs.forEach(function(p) {
      const tr = document.createElement('tr');
      const cpu_pct = Math.min(p.cpu_percent, 100);
      tr.innerHTML =
        '<td class="pid">' + p.pid + '</td>' +
        '<td title="' + (p.name || '') + '">' + (p.name || '—').substring(0, 24) + '</td>' +
        '<td>' + cpu_pct.toFixed(1) + '%' +
          '<span class="pbar-wrap"><span class="pbar" style="width:' + cpu_pct + '%"></span></span>' +
        '</td>' +
        '<td>' + (p.memory_percent !== null ? p.memory_percent.toFixed(1) + '%' : '—') + '</td>';
      tbody.appendChild(tr);
    });
  }

  // ── Main fetch loop ──────────────────────────────────────────────────
  async function fetch_metrics() {
    try {
      const resp = await fetch('/metrics');
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      const d = await resp.json();
      const now = Date.now();

      // CPU overall
      const cpu_pct = d.cpu.percent;
      document.getElementById('cpu-pct').textContent   = cpu_pct.toFixed(1) + '%';
      document.getElementById('cpu-pct').style.color   = color_for(cpu_pct);
      document.getElementById('cpu-sub').textContent   =
        d.cpu.count + ' logical cores';
      set_bar(document.getElementById('cpu-bar'), cpu_pct);

      // Memory
      const mem_pct = d.memory.percent;
      document.getElementById('mem-pct').textContent  = mem_pct.toFixed(1) + '%';
      document.getElementById('mem-pct').style.color  = color_for(mem_pct);
      document.getElementById('mem-sub').textContent  =
        fmt_bytes(d.memory.used) + ' / ' + fmt_bytes(d.memory.total);
      set_bar(document.getElementById('mem-bar'), mem_pct);

      // Disk
      const disk_pct = d.disk.percent;
      document.getElementById('disk-pct').textContent = disk_pct.toFixed(1) + '%';
      document.getElementById('disk-pct').style.color = color_for(disk_pct);
      document.getElementById('disk-sub').textContent =
        fmt_bytes(d.disk.used) + ' / ' + fmt_bytes(d.disk.total);
      set_bar(document.getElementById('disk-bar'), disk_pct);

      // Network rates
      let up_rate = 0, dn_rate = 0;
      if (prev !== null && prev_ts !== null) {
        const dt = (now - prev_ts) / 1000;
        if (dt > 0) {
          up_rate = Math.max(0, (d.network.bytes_sent - prev.bytes_sent) / dt);
          dn_rate = Math.max(0, (d.network.bytes_recv - prev.bytes_recv) / dt);
        }
      }
      document.getElementById('net-up').textContent       = fmt_rate(up_rate);
      document.getElementById('net-dn').textContent       = fmt_rate(dn_rate);
      document.getElementById('net-up-total').textContent = 'Total: ' + fmt_bytes(d.network.bytes_sent);
      document.getElementById('net-dn-total').textContent = 'Total: ' + fmt_bytes(d.network.bytes_recv);
      prev    = d.network;
      prev_ts = now;

      // Per-core
      update_cores(d.cpu.per_cpu);

      // Processes
      update_procs(d.processes);

      // Status
      document.getElementById('status-text').textContent = 'Live';
      document.getElementById('dot').style.background    = 'var(--green)';
      document.getElementById('dot').style.boxShadow     = '0 0 6px var(--green)';
      document.getElementById('ts').textContent =
        'Last updated: ' + new Date().toLocaleTimeString();

    } catch (err) {
      document.getElementById('status-text').textContent = 'Error: ' + err.message;
      document.getElementById('dot').style.background    = 'var(--red)';
      document.getElementById('dot').style.boxShadow     = '0 0 6px var(--red)';
    }
  }

  fetch_metrics();
  setInterval(fetch_metrics, 2000);
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Metrics collection
# ---------------------------------------------------------------------------

def get_metrics():
    """Collect and return system metrics as a dict."""
    cpu_pct     = psutil.cpu_percent(interval=0.1)
    per_cpu     = psutil.cpu_percent(interval=None, percpu=True)
    vm          = psutil.virtual_memory()
    disk        = psutil.disk_usage('/')
    net         = psutil.net_io_counters()

    # Top 10 processes by CPU usage
    procs = []
    for p in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
        try:
            info = p.info
            procs.append({
                'pid':            info['pid'],
                'name':           info['name'],
                'cpu_percent':    info['cpu_percent'] or 0.0,
                'memory_percent': round(info['memory_percent'], 2) if info['memory_percent'] else 0.0,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    procs.sort(key=lambda x: x['cpu_percent'], reverse=True)
    procs = procs[:10]

    return {
        'cpu': {
            'percent': cpu_pct,
            'per_cpu': per_cpu,
            'count':   psutil.cpu_count(logical=True),
        },
        'memory': {
            'total':   vm.total,
            'used':    vm.used,
            'percent': vm.percent,
        },
        'disk': {
            'total':   disk.total,
            'used':    disk.used,
            'percent': disk.percent,
        },
        'network': {
            'bytes_sent': net.bytes_sent,
            'bytes_recv': net.bytes_recv,
        },
        'processes': procs,
    }


# ---------------------------------------------------------------------------
# HTTP request handler
# ---------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Suppress default access log noise
        pass

    def do_GET(self):
        if self.path == '/metrics':
            self._serve_metrics()
        elif self.path in ('/', '/index.html'):
            self._serve_html()
        else:
            self.send_error(404, 'Not found')

    def _serve_metrics(self):
        try:
            data    = get_metrics()
            payload = json.dumps(data).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.wfile.write(payload)
        except Exception as exc:
            self.send_error(500, str(exc))

    def _serve_html(self):
        payload = HTML.encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    server = HTTPServer((HOST, PORT), Handler)
    url    = f'http://{HOST}:{PORT}'

    # Graceful shutdown on Ctrl-C
    def _shutdown(signum, frame):
        print('\nShutting down…')
        threading.Thread(target=server.shutdown, daemon=True).start()
        sys.exit(0)

    signal.signal(signal.SIGINT,  _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    print(f'SysMon running at {url}')
    print('Press Ctrl+C to stop.')

    # Open browser after a short delay so the server is ready
    def _open_browser():
        time.sleep(0.8)
        webbrowser.open(url)

    threading.Thread(target=_open_browser, daemon=True).start()

    server.serve_forever()


if __name__ == '__main__':
    main()
