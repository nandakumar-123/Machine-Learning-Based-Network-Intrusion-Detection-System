from flask import Flask, render_template, jsonify, request, session, redirect, url_for
import threading
import os
from rl_agent import DQNAgent
from monitor import NetworkMonitor
from database import init_db, log_decision, get_logs

app = Flask(__name__)
app.secret_key = 'ai_sentinel_secret_key_change_me'


# Global state for dashboard
live_decisions = []
MAX_LIVE = 15

# Initialize AI with 10 state features (v3.0 Ultra)
agent = DQNAgent(state_dim=10, n_actions=2)
try:
    agent.load_model("backend/models/dqn_intrusion.pt")
except Exception as e:
    print(f"[!] AI Brain Upgrade: Old model reset to 10-Dimensions ({e})")
init_db()

def monitor_callback(result):
    global live_decisions
    log_id = log_decision(result)
    result['id'] = log_id
    live_decisions.insert(0, result)
    if len(live_decisions) > MAX_LIVE:
        live_decisions.pop()
    
    if len(live_decisions) > MAX_LIVE:
        live_decisions.pop()
    # ---------------------------------

monitor_instance = None

def start_monitoring():
    global monitor_instance
    monitor_instance = NetworkMonitor(agent, callback=monitor_callback)
    try:
        monitor_instance.start()
    except Exception as e:
        print(f"Monitor Error: {e}")

from flask import request
@app.route('/api/feedback', methods=['POST'])
def handle_feedback():
    data = request.json
    log_id = data.get('log_id')
    correct_decision = data.get('correct_decision', 'ALLOW')
    
    import sqlite3
    conn = sqlite3.connect("backend/models/intrusion_logs.db")
    c = conn.cursor()
    c.execute("SELECT raw_state, decision FROM logs WHERE id=?", (log_id,))
    row = c.fetchone()
    conn.close()
    
    if not row or not row[0]:
        return jsonify({'status': 'error', 'message': 'Log or state not found'})
    
    raw_state_str, previous_decision = row
    
    try:
        import numpy as np
        state_arr = np.array([float(x) for x in raw_state_str.split(',')]).reshape(1, -1)
        
        # Scale state if scaler exists
        if monitor_instance and monitor_instance.scaler:
            state = monitor_instance.scaler.transform(state_arr)[0]
        else:
            state = state_arr[0]
            
        # Action mappings: 0=ALLOW, 1=BLOCK
        wrong_action = 1 if previous_decision == "BLOCK" else 0
        correct_action = 1 if correct_decision == "BLOCK" else 0
        
        # Train AI instantly
        agent.online_learn(state, wrong_action, correct_action)
        
        # Update database log to reflect the manual correction
        conn = sqlite3.connect("backend/models/intrusion_logs.db")
        c = conn.cursor()
        c.execute("UPDATE logs SET decision = ? WHERE id = ?", (f"{correct_decision} (Learned)", log_id))
        conn.commit()
        conn.close()
        
        return jsonify({'status': 'success'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/block_manual', methods=['POST'])
def handle_manual_block():
    data = request.json
    ip = data.get('ip')
    
    if not ip:
        return jsonify({'status': 'error', 'message': 'No IP provided'})
        
    try:
        from firewall_manager import FirewallManager
        fw = FirewallManager()
        blocked = fw.block_ip(ip)
        
        if blocked:
            return jsonify({'status': 'success', 'message': f'IP {ip} has been blocked at the firewall.'})
        else:
            return jsonify({'status': 'error', 'message': f'Could not block {ip}. Check if it is a whitelisted safe IP or if you are running as Admin.'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/export')
def export_logs():
    import csv
    import io
    from flask import Response
    
    logs = get_logs(1000)
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow(['ID', 'Timestamp', 'IP Address', 'Country', 'Traffic Level', 'Rate', 'Port Scan', 'AI Decision'])
    
    for l in logs:
        writer.writerow([l['id'], l['timestamp'], l['ip'], l.get('country', 'Unknown'), l['traffic_level'], l['request_rate'], l['port_scan'], l['decision']])
    
    response = Response(output.getvalue(), mimetype='text/csv')
    response.headers["Content-Disposition"] = "attachment; filename=security_report.csv"
    return response

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        if request.form['username'] != 'admin' or request.form['password'] != 'admin':
            error = 'Invalid Credentials. Please try again.'
        else:
            session['logged_in'] = True
            return redirect(url_for('index'))
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    return redirect(url_for('login'))

@app.route('/')
def index():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    return render_template('index.html')

@app.route('/logs')
def logs():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    return render_template('logs.html')

@app.route('/api/live')
def api_live():
    return jsonify(live_decisions)

@app.route('/api/history')
def api_history():
    return jsonify(get_logs(100))

@app.route('/api/stats')
def api_stats():
    try:
        logs = get_logs(200)
        counts = {"ALLOW": 0, "BLOCK": 0, "ALERT": 0}
        for l in logs:
            if not l.get('decision'): continue
            # Strip "(Learned)" suffix if present
            decision = l['decision'].split(' ')[0].upper()
            counts[decision] = counts.get(decision, 0) + 1
        return jsonify(counts)
    except Exception as e:
        print(f"Stats API Error: {e}")
        return jsonify({"ALLOW": 0, "BLOCK": 0, "ALERT": 0, "error": str(e)}), 500

@app.route('/api/ai_status')
def ai_status():
    return jsonify({
        'epsilon': round(agent.epsilon, 4),
        'memory_size': len(agent.memory),
        'memory_max': agent.memory.maxlen,
        'device': str(agent.device),
        'state_dim': agent.state_dim,
        'batch_size': agent.batch_size,
        'gamma': agent.gamma,
    })

@app.route('/api/unblock_all', methods=['POST'])
def unblock_all():
    try:
        from firewall_manager import FirewallManager
        fw = FirewallManager()
        fw.unblock_all()
        return jsonify({'status': 'success', 'message': 'All AI firewall rules have been cleared.'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

def start_background_tasks():
    t = threading.Thread(target=start_monitoring, daemon=True)
    t.start()

if __name__ == '__main__':
    start_background_tasks()
    app.run(host='0.0.0.0', port=5000, debug=False)
