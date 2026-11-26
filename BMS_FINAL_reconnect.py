import argparse
import csv
from pathlib import Path
from datetime import datetime
from flask import send_file
import threading
import time
from collections import deque
from flask import Flask, jsonify, request
import serial
from serial.tools import list_ports

app = Flask(__name__)
lock = threading.Lock()
latest = {}
history = deque(maxlen=120)
last_seen = 0
status = 'Connecting'
active_connection = None
LOG_DIR = Path(__file__).resolve().parent
LOG_DIR.mkdir(exist_ok=True)
SENSOR_LOG = LOG_DIR / 'bms_final_readings.csv'
ALARM_LOG = LOG_DIR / 'bms_final_alarms.csv'
COLUMNS = ['timestamp','Mode','Temp','Humidity','Fan','Damper','Light','LED','Alarm','Ack','Faults','Uptime','Stop','Test','Vent','Hot','Humid','Dark']
events = deque(maxlen=50)
last_alarm = None
last_signature = None
if ALARM_LOG.exists():
    try:
        with ALARM_LOG.open(newline="",encoding="utf-8") as f:
            for event in csv.DictReader(f): events.appendleft(event)
    except OSError: pass

def append_csv(path, columns, row):
    new = not path.exists() or path.stat().st_size == 0
    with path.open('a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        if new: writer.writeheader()
        writer.writerow(row)

def record(data):
    global last_alarm, last_signature
    stamp = datetime.now().astimezone().isoformat(timespec='seconds')
    append_csv(SENSOR_LOG, COLUMNS, dict(data, timestamp=stamp))
    alarm = data.get('Alarm')
    signature = (alarm, data.get('Faults'), data.get('Ack'))
    if signature != last_signature:
        reason = ''
        if alarm == 'ACTIVE':
            reasons = []
            if data.get('Temp') == 'ERROR' or data.get('Humidity') == 'ERROR': reasons.append('Sensor error')
            else:
                if float(data['Temp']) > int(data.get('Hot',90)): reasons.append('High temperature')
                if float(data['Humidity']) > int(data.get('Humid',70)): reasons.append('High humidity')
            reason = ', '.join(reasons) or 'Unknown'
        if alarm == 'ACTIVE' or last_alarm == 'ACTIVE':
            if data.get('Ack') == 'YES': reason += ' (acknowledged)'
            event = dict(timestamp=stamp, status=alarm, reason=reason)
            append_csv(ALARM_LOG, ['timestamp','status','reason'], event)
            events.appendleft(event)
        last_alarm = alarm
        last_signature = signature

COMMANDS = {'STOP':'!','RESUME':'R','TEST':'T','CANCEL_TEST':'X','ACK':'K','AUTO':'A','MANUAL':'M','FAN_0':'0','FAN_50':'1','FAN_75':'2','FAN_100':'3','DAMPER_0':'4','DAMPER_45':'5','DAMPER_67':'6','DAMPER_90':'7','LIGHT_ON':'L','LIGHT_OFF':'D'}

def read_arduino(port):
    global latest, last_seen, status, active_connection
    while True:
        try:
            available = [p.device for p in list_ports.comports() if 'usbmodem' in p.device or 'usbserial' in p.device or 'ttyACM' in p.device]
            selected = port if port else (available[0] if len(available)==1 else None)
            if not selected: raise OSError('Connect one Arduino or specify --port')
            print('Opening serial port:', selected, flush=True)
            with serial.Serial(selected, 9600, timeout=1, write_timeout=0.5, exclusive=True) as connection:
                with lock:
                    status = 'Waiting for Arduino on ' + selected
                    active_connection = connection
                    last_seen = 0
                # Opening a Uno serial port may reset the microcontroller.
                last_valid = time.monotonic()
                last_raw = ''
                pending = bytearray()
                first = True
                while True:
                    raw = connection.readline()
                    if raw:
                        pending.extend(raw)
                        if len(pending) > 4096:
                            pending.clear()
                        if raw.endswith(b'\n') and pending:
                            line = pending.decode('utf-8', errors='replace').strip()
                            pending.clear()
                            last_raw = line[:300]
                            data = None
                            if line == 'SYSTEM OFF':
                                data = {'Mode':'STANDBY','Alarm':'DISABLED'}
                            elif line.startswith('Mode:'):
                                candidate = dict(part.strip().split(': ', 1) for part in line.split('|') if ': ' in part)
                                if all(k in candidate for k in ('Temp','Humidity','Fan','Damper','Light','LED','Alarm')):
                                    data = candidate
                            if data is not None:
                                last_valid = time.monotonic()
                                if first:
                                    print('Valid Arduino telemetry:', line, flush=True)
                                    first = False
                                with lock:
                                    latest = data
                                    last_seen = last_valid
                                    status = 'Connected'
                                    try:
                                        record(data)
                                    except (OSError, ValueError, KeyError) as exc:
                                        print('Logging error:', exc, flush=True)
                                    try:
                                        history.append([time.strftime('%H:%M:%S'), float(data['Temp']), float(data['Humidity'])])
                                    except (ValueError, KeyError):
                                        pass
                    if time.monotonic() - last_valid > 12:
                        reason = ('No valid telemetry; last line: ' + repr(last_raw)) if last_raw else 'No serial data received for 12 seconds'
                        raise OSError(reason)
        except (serial.SerialException, OSError) as exc:
            print('Serial reconnect:', exc, flush=True)
            with lock:
                status = str(exc)
                active_connection = None
                last_seen = 0
            time.sleep(2)

@app.route('/api/data')
def data():
    with lock:
        return jsonify(values=latest, history=list(history), online=bool(last_seen and time.monotonic()-last_seen<5), status=status, events=list(events))

@app.post('/api/control')
def control():
    body = request.get_json(silent=True)
    command = body.get('command') if isinstance(body, dict) else None
    if not isinstance(command, str) or command not in COMMANDS:
        return jsonify(error='Invalid command'), 400
    with lock:
        if not active_connection or not last_seen or time.monotonic()-last_seen >= 5:
            return jsonify(error='Arduino offline'), 503
        mode = latest.get('Mode')
        if mode not in ('AUTO', 'MANUAL') and command not in ('STOP','RESUME','CANCEL_TEST'):
            return jsonify(error='Wake system with IR remote first'), 409
        if command not in ('AUTO','MANUAL','ACK','STOP','RESUME','TEST','CANCEL_TEST') and mode != 'MANUAL':
            return jsonify(error='Switch to manual mode first'), 409
        try:
            active_connection.write(COMMANDS[command].encode('ascii'))
        except (serial.SerialException, OSError) as exc:
            return jsonify(error=str(exc)), 503
    return jsonify(message='Command sent; verify updated telemetry')

@app.post('/api/settings')
def settings():
    b=request.get_json(silent=True)
    if not isinstance(b,dict): return jsonify(error='Invalid settings'),400
    vals=[b.get(k) for k in ('Vent','Hot','Humid','Dark')]
    if any(type(v) is not int for v in vals): return jsonify(error='Use integers'),400
    v,t,h,l=vals
    if not (65<=v<=85 and 86<=t<=105 and t>=v+10 and 40<=h<=90 and 100<=l<=900): return jsonify(error='Invalid range; alarm must be at least 10°F above ventilation start'),400
    with lock:
        if not active_connection or not last_seen or time.monotonic()-last_seen>=5 or latest.get('Mode') not in ('AUTO','MANUAL') or 'Vent' not in latest: return jsonify(error='Final firmware not online'),503
        try: active_connection.write(('@'+','.join(map(str,vals))+'\n').encode('ascii'))
        except (serial.SerialException,OSError) as exc: return jsonify(error=str(exc)),503
    return jsonify(message='Settings sent; confirm applied values below')

@app.get('/download/<kind>')
def download(kind):
    path = {'readings': SENSOR_LOG, 'alarms': ALARM_LOG}.get(kind)
    if path is None or not path.exists():
        return 'No records yet', 404
    with lock:
        return send_file(path, as_attachment=True, max_age=0)

@app.route('/')
def home():
    return '''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BMS | Live Operations</title><style>
*{box-sizing:border-box}body{background:#101722;color:#eaf0f8;font:16px system-ui,sans-serif;margin:0}main{max-width:1100px;margin:auto;padding:35px 22px}header{display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap}h1{font-size:clamp(25px,4vw,38px);margin:8px 0}p{color:#98abc2}.eyebrow{font-size:12px;letter-spacing:2px;color:#75c8ef;font-weight:700}.pill{border:1px solid #40516a;padding:8px 14px;border-radius:24px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin:24px 0}.tile,.panel{background:#192435;border:1px solid #2c3a50;border-radius:15px;padding:22px}.label{color:#a8b8ca;font-size:13px;text-transform:uppercase;letter-spacing:1px}.value{font-size:36px;font-weight:650;margin:12px 0}.panel{margin:14px 0}canvas{width:100%;height:220px;display:block}.good{color:#6ee7a8}.bad{color:#ff8989}.muted{color:#98abc2}footer{font-size:13px;color:#98abc2}h2{font-size:18px;margin:0 0 15px}.statusrow{display:flex;justify-content:space-between;gap:15px;flex-wrap:wrap}button{background:#25374d;color:#eaf0f8;border:1px solid #526781;border-radius:8px;padding:10px 16px;margin:4px;cursor:pointer;font:inherit}button:disabled{opacity:.35;cursor:not-allowed}.controls p{margin:12px 0 4px}.controls button.selected{border-color:#75c8ef;background:#244b62}@keyframes spin{to{transform:rotate(360deg)}}header{border-bottom:1px solid #33465c;padding-bottom:20px;margin-bottom:20px}body{background:radial-gradient(ellipse at top right,#192f45,#101722 55%)}.tile,.panel{box-shadow:0 5px 18px #0002}input{background:#101722;color:#eaf0f8;border:1px solid #526781;border-radius:6px;padding:8px;width:86px;margin:6px}a{color:#75c8ef}button:hover:not(:disabled){filter:brightness(1.2)}</style></head><body><main><header><div><div class="eyebrow">EMBEDDED SYSTEMS / UNO R3</div><h1>Building Management System</h1><p>Live environmental monitoring & automation</p></div><div id="connection" class="pill">Connecting...</div></header><div class="panel statusrow"><div>Operating mode: <b id="mode">--</b></div><div>Alarm: <b id="alarm">--</b></div></div><div class="grid" id="tiles"></div><div class="panel statusrow"><div>Arduino uptime: <b id="uptime">--</b></div><div>Safety state: <b id="safety">--</b></div></div><div class="panel"><h2>Maintenance &amp; shutdown</h2><button data-cmd="STOP" style="background:#792d37">Software shutdown</button><button data-cmd="RESUME">Resume AUTO</button><button data-cmd="TEST">Run 18-second diagnostic</button><button data-cmd="CANCEL_TEST">Cancel diagnostic</button><p>Diagnostic drives each actuator in sequence. Verify wiring and power first. Software shutdown is not a physical emergency disconnect; reset or power cycle restarts AUTO.</p></div><div class="panel controls"><h2>System control panel</h2><p>Operating mode</p><button data-cmd="AUTO">Automatic</button><button data-cmd="MANUAL">Manual</button><p>Fan command</p><button data-cmd="FAN_0">OFF</button><button data-cmd="FAN_50">50%</button><button data-cmd="FAN_75">75%</button><button data-cmd="FAN_100">100%</button><p>Damper command</p><button data-cmd="DAMPER_0">0°</button><button data-cmd="DAMPER_45">45°</button><button data-cmd="DAMPER_67">67°</button><button data-cmd="DAMPER_90">90°</button><p>Lighting command</p><button data-cmd="LIGHT_ON">ON</button><button data-cmd="LIGHT_OFF">OFF</button><p id="feedback" role="status">Waiting for telemetry. Switch to manual to control outputs.</p></div><div class="panel"><h2>Alarm acknowledgment</h2><button id="ack" data-cmd="ACK">Acknowledge / silence buzzer</button><p id="ackstate">--</p><h2>Automation settings</h2><p>Settings are saved in Arduino EEPROM when changed. Fan stages start at the ventilation threshold, +5°F and +10°F.</p><form id="settings"><label>Ventilation °F <input type="number" id="Vent" min="65" max="85" value="75" required></label> <label>Heat alarm °F <input type="number" id="Hot" min="86" max="105" value="90" required></label> <label>Humidity % <input type="number" id="Humid" min="40" max="90" value="70" required></label> <label>Dark threshold <input type="number" id="Dark" min="100" max="900" value="300" required></label><button id="save" disabled>Apply settings</button></form><p id="applied">Waiting for firmware</p><p id="settingmsg" role="status"></p></div><div class="panel"><h2>Building visualization · commanded states</h2><div style="border:2px solid #526781;border-radius:12px;padding:24px;display:flex;justify-content:space-around;flex-wrap:wrap;gap:20px"><div>Ventilation <div id="fanvis" style="font-size:45px;display:inline-block">✣</div><p id="fantext">--</p></div><div>Room lighting <div id="lamp" style="font-size:40px">◉</div><p id="lamptext">--</p></div><div>Air damper <svg width="90" height="70" viewBox="0 0 90 70"><rect x="10" y="10" width="70" height="50" fill="none" stroke="#526781"/><line id="blade" x1="20" y1="35" x2="70" y2="35" stroke="#75c8ef" stroke-width="7"/></svg><p id="dampertext">--</p></div></div></div><div class="panel"><h2>Historical records</h2><p>Records are saved locally while this server is running.</p><a style="color:#75c8ef" href="/download/readings">Download sensor CSV</a> · <a style="color:#75c8ef" href="/download/alarms">Download alarm CSV</a><h2 style="margin-top:24px">Alarm history · latest 50 events</h2><div id="events">No events yet</div></div><div class="panel"><h2>Temperature history · °F</h2><canvas id="temp"></canvas></div><div class="panel"><h2>Humidity history · %</h2><canvas id="humidity"></canvas></div><footer>Arduino USB telemetry · Local control dashboard FINAL · Fan speed, damper and lighting are commanded states, not independent physical feedback. <span id="detail"></span></footer></main><script>
const fields=[['Temp','Temperature','°F'],['Humidity','Humidity','%'],['Fan','Fan command',''],['Damper','Damper command','°'],['Light','Light sensor',''],['LED','Lighting command','']];
for(const [key,label] of fields){const tile=document.createElement('div');tile.className='tile';tile.innerHTML=`<div class="label">${label}</div><div class="value" id="v${key}">--</div>`;document.getElementById('tiles').append(tile)}
function plot(id,rows,index,color){const c=document.getElementById(id), w=c.clientWidth,h=220,d=window.devicePixelRatio||1;c.width=w*d;c.height=h*d;const ctx=c.getContext('2d');ctx.scale(d,d);ctx.font='12px system-ui';const vals=rows.map(r=>r[index]);if(!vals.length){ctx.fillStyle='#98abc2';ctx.fillText('Waiting for valid sensor readings...',15,30);return}const lo=Math.floor(Math.min(...vals)-1),hi=Math.ceil(Math.max(...vals)+1),left=44,right=w-12,top=12,bottom=h-30;for(let i=0;i<=4;i++){let y=top+(bottom-top)*i/4;ctx.strokeStyle='#304057';ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();ctx.fillStyle='#98abc2';ctx.fillText((hi-(hi-lo)*i/4).toFixed(1),0,y+4)}ctx.strokeStyle=color;ctx.lineWidth=2.5;ctx.beginPath();vals.forEach((v,i)=>{let x=left+(right-left)*i/Math.max(1,vals.length-1),y=bottom-(bottom-top)*(v-lo)/(hi-lo);i?ctx.lineTo(x,y):ctx.moveTo(x,y)});ctx.stroke();if(vals.length===1){ctx.fillStyle=color;ctx.beginPath();ctx.arc(left,bottom-(bottom-top)*(vals[0]-lo)/(hi-lo),4,0,Math.PI*2);ctx.fill()}ctx.fillStyle='#98abc2';ctx.fillText(rows[0][0],left,h-6);if(rows.length>1)ctx.fillText(rows[rows.length-1][0],Math.max(left,right-55),h-6)}
const buttons=[...document.querySelectorAll('[data-cmd]')];let pending=false;
function controls(v,online){for(const b of buttons){const cmd=b.dataset.cmd, mode=['AUTO','MANUAL','ACK'].includes(cmd);b.disabled=pending||!online||!['AUTO','MANUAL'].includes(v.Mode)||(!mode&&v.Mode!=='MANUAL');if(cmd==='ACK')b.disabled=b.disabled||v.Alarm!=='ACTIVE'||v.Ack!=='NO';if(['STOP','RESUME','TEST','CANCEL_TEST'].includes(cmd)){b.disabled=pending||!online||(cmd==='TEST'&&!['AUTO','MANUAL'].includes(v.Mode))||(cmd==='RESUME'&&v.Mode!=='STANDBY')||(cmd==='CANCEL_TEST'&&v.Mode!=='TEST');}b.classList.toggle('selected',cmd===v.Mode||cmd==='FAN_'+String(v.Fan).replace('%','')||cmd==='DAMPER_'+v.Damper||cmd==='LIGHT_'+v.LED)}}
controls({},false);
let initialized=false;
document.getElementById('settings').onsubmit=async e=>{e.preventDefault();const m=document.getElementById('settingmsg');try{const body=Object.fromEntries(['Vent','Hot','Humid','Dark'].map(k=>[k,Number(document.getElementById(k).value)]));const r=await fetch('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const d=await r.json();m.textContent=d.message||d.error}catch(e){m.textContent='Server unavailable'}};
for(const b of buttons)b.onclick=async()=>{if(['TEST','RESUME'].includes(b.dataset.cmd)&&!confirm('This may energize motors. Confirm safe power and clear moving parts.'))return;pending=true;buttons.forEach(x=>x.disabled=true);const f=document.getElementById('feedback');try{const r=await fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({command:b.dataset.cmd})});const d=await r.json();f.textContent=d.message||d.error}catch(e){f.textContent='Command failed: server unavailable'}finally{pending=false}};
async function refresh(){try{const r=await fetch('/api/data',{cache:'no-store'});const d=await r.json(),v=d.online?d.values:{};controls(v,d.online);document.getElementById('uptime').textContent=v.Uptime===undefined?'--':Math.floor(Number(v.Uptime)/3600)+'h '+Math.floor(Number(v.Uptime)%3600/60)+'m '+Number(v.Uptime)%60+'s';document.getElementById('safety').textContent=v.Stop==='YES'?'Shutdown latched':v.Mode==='TEST'?'Diagnostic running':v.Mode||'Unknown';const ready=d.online&&v.Vent!==undefined&&['AUTO','MANUAL'].includes(v.Mode);document.getElementById('save').disabled=!ready;document.getElementById('ackstate').textContent=v.Ack==='YES'?'Acknowledged — warning remains active':v.Alarm==='ACTIVE'?'Alarm sounding / unacknowledged':'No active alarm';document.getElementById('applied').textContent=ready?`Applied: ventilation ${v.Vent}°F, heat ${v.Hot}°F, humidity ${v.Humid}%, darkness ${v.Dark} / ${Number(v.Dark)+40}`:'Waiting for final firmware';if(ready&&!initialized){for(const k of ['Vent','Hot','Humid','Dark'])document.getElementById(k).value=v[k];initialized=true}const conn=document.getElementById('connection');conn.textContent=d.online?'● Live connection':'● Offline / waiting';conn.className='pill '+(d.online?'good':'bad');document.getElementById('detail').textContent=d.online?'':d.status;for(const [k,l,u] of fields){let x=v[k];document.getElementById('v'+k).textContent=x===undefined?'--':x==='ERROR'?'ERROR':x+u}document.getElementById('mode').textContent=v.Mode||'--';const a=document.getElementById('alarm');a.textContent=v.Alarm||'UNKNOWN';a.className=v.Alarm==='ACTIVE'?'bad':v.Alarm==='NORMAL'?'good':'muted';const speed=parseInt(v.Fan)||0;document.getElementById('fanvis').style.animation=speed?`spin ${150/speed}s linear infinite`:'none';document.getElementById('fantext').textContent=v.Fan||'--';document.getElementById('lamp').style.color=v.LED==='ON'?'#ffe078':'#526781';document.getElementById('lamptext').textContent=v.LED||'--';document.getElementById('blade').setAttribute('transform',`rotate(${Number(v.Damper)||0} 45 35)`);document.getElementById('dampertext').textContent=v.Damper===undefined?'--':v.Damper+'°';document.getElementById('events').textContent=d.events.length?'':'No events yet';for(const e of d.events){const row=document.createElement('p');row.textContent=e.timestamp+' · '+e.status+' '+e.reason;document.getElementById('events').append(row)}plot('temp',d.history,1,'#f7b267');plot('humidity',d.history,2,'#68c6ef')}catch(e){controls({},false);document.getElementById('save').disabled=true;document.getElementById('connection').textContent='Dashboard server offline';document.getElementById('connection').className='pill bad';for(const [k] of fields)document.getElementById('v'+k).textContent='--';document.getElementById('mode').textContent='--';document.getElementById('alarm').textContent='UNKNOWN'}finally{setTimeout(refresh,1000)}}refresh();</script></body></html>'''

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', default=None)
    args = parser.parse_args()
    threading.Thread(target=read_arduino, args=(args.port,), daemon=True).start()
    app.run(host='127.0.0.1', port=5001, debug=False)
