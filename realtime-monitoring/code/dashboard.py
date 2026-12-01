# USYD CODE CITATION ACKNOWLEDGEMENT
# I declare that the core implementation was developed by our team.
# OpenAI Codex was used to assist with integration, debugging, and refinement.
# The team made the final technical decisions, reviewed the changes,
# and verified the implementation independently.

"""Receive MQTT events and serve the live map."""
import argparse
import json
import logging
import os
import threading
from collections import Counter
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import paho.mqtt.client as mqtt
from storage import EventStore

TOPIC = os.environ.get('MQTT_TOPIC', 'COMP5339/Group06/charger/events')

class Application:
    def __init__(self, db, log_path):
        self.store = EventStore(db)
        self.store.migrate()
        self.lock = threading.RLock()
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log = self.log_path.open('a', buffering=1)
        self.counts = Counter()
        self.connected = False
        self.subscribed = False
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.client.on_connect = self.on_connect
        self.client.on_subscribe = self.on_subscribe
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect
        if os.environ.get('MQTT_USERNAME'):
            self.client.username_pw_set(os.environ['MQTT_USERNAME'], os.environ.get('MQTT_PASSWORD'))

    def record(self, item):
        self.log.write(json.dumps({'at':datetime.now(timezone.utc).isoformat(), **item}, default=str)+'\n')

    def on_connect(self, client, userdata, flags, reason_code, properties):
        self.connected = reason_code == 0
        self.record({'action':'connect','reason_code':str(reason_code),'topic':TOPIC})
        if self.connected: client.subscribe(TOPIC, qos=1)

    def on_subscribe(self, client, userdata, mid, reason_codes, properties):
        self.subscribed = bool(reason_codes) and all(not code.is_failure for code in reason_codes)
        self.record({'action':'subscribe','mid':mid,'success':self.subscribed,'topic':TOPIC})

    def on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.connected = False
        self.subscribed = False
        self.record({'action':'disconnect','reason_code':str(reason_code)})

    def on_message(self, client, userdata, msg):
        with self.lock:
            self.counts['received'] += 1
            try:
                result = self.store.ingest_raw(msg.payload)
                self.counts[result['status']] += 1
                self.record({'action':'delivery','topic':msg.topic,'mid':msg.mid,'event_key':result['event_key'], 'status':result['status'],'reason':result['reason']})
            except Exception as exc:
                self.counts['errors'] += 1
                self.record({'action':'error','topic':msg.topic,'mid':msg.mid,'error':repr(exc)})
                logging.exception('MQTT delivery processing failed')

    def start(self):
        self.client.connect(os.environ.get('MQTT_HOST','127.0.0.1'),int(os.environ.get('MQTT_PORT','1883')),60)
        self.client.loop_start()

    def stop(self):
        self.client.disconnect()
        self.client.loop_stop()
        self.store.close()
        self.log.close()

    def state(self, session_id=None, station_id=None):
        with self.lock:
            c=self.store.connection
            stations=c.execute('''SELECT c.record_id, coalesce(nullif(c.site_name,''),nullif(c.Station_name,''),nullif(c.address,''),c.record_id),
                 coalesce(c.address,c.Station_address,''), coalesce(c.operator_clean,c.Operator,''),
                 coalesce(c.charger_type_clean,c.Charger_Type,''), c.latitude,c.longitude,
                 c.number_of_plugs_clean,a.plug_types
                 FROM chargers c LEFT JOIN charger_augmentation a USING(record_id)
                 WHERE c.record_id IN (SELECT DISTINCT station_id FROM event_facts WHERE state='accepted')
                 AND c.latitude IS NOT NULL AND c.longitude IS NOT NULL''').fetchall()
            prices={x[0]:x[1] for x in self.store.current_prices()}
            active=self.store.active_sessions()
            usage=self.store.usage_statistics()
            pricing=self.store.pricing_statistics()
            counts=dict(c.execute('SELECT event_type,count(*) FROM event_facts WHERE state=\'accepted\' GROUP BY 1').fetchall())
            facts=dict(c.execute('SELECT state,count(*) FROM event_facts GROUP BY 1').fetchall())
            sessions=c.execute('''SELECT s.session_id,s.station_id,s.connector_id,s.start_ts,e.end_ts
                 FROM charging_sessions s LEFT JOIN session_ends e USING(session_id)
                 WHERE (? IS NULL OR s.station_id=?)
                 ORDER BY s.start_ts DESC LIMIT 250''', [station_id, station_id]).fetchall()
            occupied=Counter(x[1] for x in active)
            connectors=Counter((x[1],x[2]) for x in active)
            conflicts={station for (station,connector),n in connectors.items() if n>1}
            if station_id:
                active = [x for x in active if x[1] == station_id]
                sessions = [x for x in sessions if x[1] == station_id]
            station_usage = self.store.usage_statistics(station_id) if station_id else []
            popup_session = next((x[0] for x in active if x[0] == session_id), None)
            if station_id and not popup_session and active:
                popup_session = active[0][0]
            popup_history = self.store.meter_history(popup_session) if station_id and popup_session else []
            selected=session_id or (active[0][0] if active else (sessions[0][0] if sessions else None))
            history=self.store.meter_history(selected) if selected else []
            return {'connected':self.connected,'subscribed':self.subscribed,'topic':TOPIC,
                'delivery_counts':dict(self.counts),'fact_counts':counts,'fact_states':facts,
                'receipts':c.execute('SELECT count(*) FROM event_receipts').fetchone()[0],
                'stations':[{'id':r[0],'name':r[1],'address':r[2],'operator':r[3], 'charger_type':r[4],
                  'lat':r[5],'lon':r[6],'connectors':r[7],'plug_types':r[8] or 'Unknown',
                  'price':prices.get(r[0]),'occupied':occupied[r[0]],'conflict':r[0] in conflicts} for r in stations],
                'active_count':sum(occupied.values()),'usage':{'started':sum(x[1] for x in usage),'completed':sum(x[2] for x in usage),'metered_kwh':round(sum(x[3] or 0 for x in usage),3)},
                'pricing_updates':sum(x[1] for x in pricing),'sessions':[{'id':x[0],'station_id':x[1],'connector_id':x[2],'start':x[3].isoformat(),'end':x[4].isoformat() if x[4] else None} for x in sessions],
                'station_usage':{'started':sum(x[1] for x in station_usage),'completed':sum(x[2] for x in station_usage),'metered_kwh':round(sum(x[3] or 0 for x in station_usage),3)},
                'active_sessions':[{'id':x[0],'station_id':x[1],'connector_id':x[2]} for x in active],
                'popup_session':popup_session,
                'popup_history':[{'ts':x[0].isoformat(),'energy_kwh':x[1],'power_kw':x[2]} for x in popup_history],
                'selected_session':selected,'meter_history':[{'ts':x[0].isoformat(),'energy_kwh':x[1],'power_kw':x[2]} for x in history]}

HTML = '''<!doctype html><html><head><meta charset="utf-8"><title>COMP5339 Live EV Charging</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>body{font:15px system-ui;margin:0;color:#183037;background:#f4f8f8}header{padding:14px 22px;background:#123840;color:white}main{padding:16px;max-width:1400px;margin:auto}#stats{display:flex;gap:12px;flex-wrap:wrap}.card{background:white;padding:12px 16px;border-radius:8px;box-shadow:0 1px 4px #0002}.card b{display:block;font-size:22px}#map{height:470px;margin:14px 0;border-radius:8px}.grid{display:grid;grid-template-columns:2fr 1fr;gap:14px}.small{font-size:12px;color:#577}canvas{max-height:280px}select{max-width:100%;width:100%}@media(max-width:700px){.grid{display:block}}</style></head><body>
<header><h2>COMP5339 EV Charging Live Dashboard</h2><span id="status">Connecting…</span></header><main><div id="stats"></div><div id="map"></div><div class="grid"><div class="card"><h3>Session progress</h3><select id="session"></select><canvas id="chart"></canvas></div><div class="card"><h3>Historical usage</h3><div id="usage"></div><p class="small">Energy sums each session's maximum cumulative meter reading. Pricing average is per update.</p></div></div></main>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.8/dist/chart.umd.min.js"></script><script>
const map=L.map('map').setView([-33.8,151],7);L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'© OpenStreetMap'}).addTo(map);const markers={};let chart=null,chosen='';let selectedStation=null,popupChart=null,popupChosen='',popupBusy=false;const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function refreshPopup(){
if(!selectedStation||popupBusy)return;popupBusy=true;
const station=selectedStation;
try{const params=new URLSearchParams({station_id:station});if(popupChosen)params.set('session_id',popupChosen);
const s=await(await fetch('/api/state?'+params)).json();
if(selectedStation!==station||!markers[station].isPopupOpen())return;
const root=markers[station].getPopup().getElement(),x=s.stations.find(x=>x.id===station);if(!root||!x)return;
root.querySelector('.popup-details').innerHTML=`<b>${esc(x.name)}</b><br>${esc(x.address)}<br>Operator: ${esc(x.operator)}<br>Charger: ${esc(x.charger_type)}<br>Plug types: ${esc(x.plug_types)}<br>Price: ${x.price===null?'Not received':'$'+Number(x.price).toFixed(3)+'/kWh'}<br>Occupied connectors: ${x.occupied}/${x.connectors??'?'}<br>Session conflict: ${x.conflict?'Yes':'No'}`;
root.querySelector('.popup-history').innerHTML=`<hr>Station completed sessions: ${s.station_usage.completed}<br>Station metered energy: ${s.station_usage.metered_kwh.toFixed(3)} kWh`;
const sel=root.querySelector('.popup-session'),canvas=root.querySelector('.popup-chart');
const options=s.active_sessions.map(x=>`<option value="${esc(x.id)}">Connector ${esc(x.connector_id)} — ${esc(x.id.split(':').at(-1))}</option>`).join('');
if(sel.innerHTML!==options)sel.innerHTML=options;
popupChosen=s.popup_session||'';sel.value=popupChosen;sel.hidden=!popupChosen;canvas.hidden=!popupChosen;
root.querySelector('.popup-empty').textContent=popupChosen?'Active charging session (live)':'No active charging session';
sel.onchange=()=>{popupChosen=sel.value;refreshPopup()};
if(!popupChosen){if(popupChart){popupChart.destroy();popupChart=null}markers[station].getPopup().update();return}
const h=s.popup_history,data={labels:h.map(x=>new Date(x.ts).toLocaleTimeString()),datasets:[{label:'Energy (kWh)',data:h.map(x=>x.energy_kwh),borderColor:'#16846d',pointRadius:1,yAxisID:'y'},{label:'Power (kW)',data:h.map(x=>x.power_kw),borderColor:'#df8a20',pointRadius:1,yAxisID:'y1'}]};
if(popupChart){popupChart.data=data;popupChart.update('none')}else popupChart=new Chart(canvas,{type:'line',data,options:{animation:false,scales:{y:{type:'linear',position:'left'},y1:{type:'linear',position:'right',grid:{drawOnChartArea:false}}}}});
markers[station].getPopup().update();
}catch(e){document.getElementById('status').textContent='Popup error: '+e.message}finally{popupBusy=false}}
setInterval(refreshPopup,1500);
async function refresh(){try{const params=new URLSearchParams();if(chosen)params.set('session_id',chosen);if(selectedStation)params.set('station_id',selectedStation);const q='?'+params;const s=await (await fetch('/api/state'+q)).json();document.getElementById('status').textContent=`Broker: ${s.connected?'connected':'disconnected'} | Topic: ${s.topic} | Received: ${s.delivery_counts.received||0} | Accepted: ${s.delivery_counts.accepted||0} | Rejected: ${s.delivery_counts.rejected||0} | Duplicate: ${s.delivery_counts.duplicate||0}`;
document.getElementById('stats').innerHTML=`<div class="card"><b>${s.active_count}</b>Active sessions</div><div class="card"><b>${s.usage.completed}</b>Completed sessions</div><div class="card"><b>${s.fact_counts.meter||0}</b>Meter readings</div><div class="card"><b>${s.pricing_updates}</b>Price updates</div>`;
for(const x of s.stations){const color=x.conflict?'#c43b3b':x.occupied?'#f59e0b':'#23a36c';if(!markers[x.id]){const marker=L.circleMarker([x.lat,x.lon],{radius:9,color,fillColor:color,fillOpacity:.85}).addTo(map);markers[x.id]=marker;const content=document.createElement('div');content.innerHTML='<div class="station-popup" style="width:360px"><div class="popup-details"></div><div class="popup-history"></div><select class="popup-session"></select><div class="popup-empty"></div><canvas class="popup-chart"></canvas></div>';marker.bindPopup(content,{maxWidth:390});marker.on('popupopen',()=>{selectedStation=x.id;chosen='';popupChosen='';refreshPopup();refresh()});marker.on('popupclose',()=>{if(selectedStation===x.id){selectedStation=null;popupChosen='';if(popupChart){popupChart.destroy();popupChart=null}}})}markers[x.id].setStyle({color,fillColor:color})}

const sel=document.getElementById('session');const current=chosen||s.selected_session||'';sel.innerHTML=s.sessions.map(x=>`<option value="${esc(x.id)}">${esc(x.id.split(':').at(-1))} — ${x.end?'Completed':'Active'}</option>`).join('');if(current)sel.value=current;sel.onchange=()=>{chosen=sel.value;refresh()};const h=s.meter_history;const data={labels:h.map(x=>new Date(x.ts).toLocaleTimeString()),datasets:[{label:'Energy (kWh)',data:h.map(x=>x.energy_kwh),borderColor:'#16846d',pointRadius:1,yAxisID:'y'},{label:'Power (kW)',data:h.map(x=>x.power_kw),borderColor:'#df8a20',pointRadius:1,yAxisID:'y1'}]};if(chart)chart.destroy();chart=new Chart(document.getElementById('chart'),{type:'line',data,options:{animation:false,scales:{y:{type:'linear',position:'left',title:{display:true,text:'Energy (kWh)'}},y1:{type:'linear',position:'right',title:{display:true,text:'Power (kW)'},grid:{drawOnChartArea:false}}}}});document.getElementById('usage').innerHTML=`Started: ${s.usage.started}<br>Completed: ${s.usage.completed}<br>Metered energy: ${s.usage.metered_kwh.toFixed(3)} kWh<br>Price updates: ${s.pricing_updates}`;
}catch(e){document.getElementById('status').textContent='Dashboard error: '+e.message}}refresh();setInterval(refresh,1500);
</script></body></html>'''

def create_server(app, port, host="127.0.0.1"):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            p=urlparse(self.path)
            if p.path=='/api/state':
                sid=parse_qs(p.query).get('session_id',[None])[0]
                station=parse_qs(p.query).get('station_id',[None])[0]
                body=json.dumps(app.state(sid, station),default=str).encode();content='application/json'
            elif p.path=='/':body=HTML.encode();content='text/html; charset=utf-8'
            else:self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',content);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def log_message(self,*args):pass
    return ThreadingHTTPServer((host, port), Handler)

def serve(app, port):
    server = create_server(app, port)
    try: server.serve_forever()
    finally: server.server_close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--db',required=True);p.add_argument('--log',required=True);p.add_argument('--port',type=int,default=8765);args=p.parse_args()
    app=Application(args.db,args.log)
    try:
        app.start();print(f'Dashboard http://127.0.0.1:{args.port} topic={TOPIC}',flush=True);serve(app,args.port)
    finally:app.stop()
