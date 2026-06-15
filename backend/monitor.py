from scapy.all import sniff, IP, TCP, UDP
import time
import threading
from collections import defaultdict
import numpy as np
import pickle
import torch
from rl_agent import DQNAgent

class NetworkMonitor:
    def __init__(self, agent, callback=None):
        self.agent = agent
        self.callback = callback
        self.scaler = None
        self.load_scaler()
        
        # IP -> Stats
        self.stats = defaultdict(lambda: {
            'spkts': 0, 'dpkts': 0, 
            'sbytes': 0, 'dbytes': 0,
            'sttl': 0, 'dttl': 0,
            'ports': set(),
            'start_time': time.time()
        })
        self.window_size = 5
        self.running = False

    def load_scaler(self):
        try:
            with open("backend/models/scaler.pkl", "rb") as f:
                self.scaler = pickle.load(f)
        except:
            pass

    def packet_callback(self, pkt):
        if IP in pkt:
            src_ip = pkt[IP].src
            dst_ip = pkt[IP].dst
            
            # Outgoing
            self.stats[src_ip]['spkts'] += 1
            self.stats[src_ip]['sbytes'] += len(pkt)
            self.stats[src_ip]['sttl'] = pkt[IP].ttl
            if TCP in pkt: self.stats[src_ip]['ports'].add(pkt[TCP].dport)
            
            # Incoming
            self.stats[dst_ip]['dpkts'] += 1
            self.stats[dst_ip]['dbytes'] += len(pkt)
            self.stats[dst_ip]['dttl'] = pkt[IP].ttl
            if TCP in pkt: self.stats[dst_ip]['ports'].add(pkt[TCP].sport)

    def analyze_traffic(self):
        while self.running:
            time.sleep(self.window_size)
            snapshot = dict(self.stats)
            self.stats.clear()
            
            for ip, data in snapshot.items():
                if data['spkts'] + data['dpkts'] < 2: continue
                
                try:
                    dur = self.window_size
                    spkts, dpkts = data['spkts'], data['dpkts']
                    sbytes, dbytes = data['sbytes'], data['dbytes']
                    sttl, dttl = data['sttl'], data['dttl']
                    rate = (spkts + dpkts) / dur
                    
                    # AI v3.0: 10-Feature Extraction
                    sload = (sbytes * 8) / dur
                    dload = (dbytes * 8) / dur
                    
                    state_raw = np.array([[dur, spkts, dpkts, sbytes, dbytes, rate, sttl, dttl, sload, dload]])
                    
                    if self.scaler and self.scaler.n_features_in_ == 10:
                        state = self.scaler.transform(state_raw)[0]
                    else:
                        state = state_raw[0]
                    
                    # AI Decision
                    action_idx = self.agent.choose_action(state, train=False)
                    decision = "BLOCK" if action_idx == 1 else "ALLOW"
                    
                    # --- SMART PROTECTION LAYER (v3.1) ---
                    # 1. Protection: Force BLOCK for dangerous behavior
                    if len(data['ports']) > 25: decision = "BLOCK"
                    if rate > 500: decision = "BLOCK"
                    
                    # 2. Safety: Force ALLOW for obviously safe local traffic
                    # This prevents the AI from being too "paranoid" while it learns
                    is_local = ip.startswith("10.") or ip.startswith("192.168.") or ip.startswith("127.")
                    if is_local and rate < 50 and len(data['ports']) < 5:
                        decision = "ALLOW"
                    # ------------------------------------

                    # --- RL LEARNING: Give Reward ---
                    # We reward the AI for choosing ALLOW on safe traffic
                    # and reward it for choosing BLOCK on dangerous traffic
                    reward = 0
                    if decision == "ALLOW":
                        reward = 1 # Positive reward for staying calm
                    elif decision == "BLOCK":
                        # If expert layer forced a block, we teach the AI why
                        reward = 5 
                    
                    self.agent.remember(state, action_idx, reward, state, False)
                    
                    # Periodically train the brain to make it stronger
                    if len(self.agent.memory) % 10 == 0:
                        self.agent.train_step()
                    if len(self.agent.memory) % 100 == 0:
                        self.agent.save_model()
                    # --------------------------------

                    # Real Firewall Blocking
                    if decision == "BLOCK":
                        from firewall_manager import FirewallManager
                        if not hasattr(self, 'firewall'): self.firewall = FirewallManager()
                        if self.firewall.block_ip(ip):
                            decision = "BLOCK (Firewall Active)"

                    from geo_utils import get_country
                    country = get_country(ip)

                    port_count = len(data['ports'])
                    block_reason = ''
                    if port_count > 25:
                        block_reason = 'Port Scan Detected'
                    elif rate > 500:
                        block_reason = 'Rate Too High (DDoS)'
                    elif decision.startswith('BLOCK'):
                        block_reason = 'AI Decision'

                    result = {
                        'ip': ip, 'country': country,
                        'traffic_level': 2 if rate > 50 else (1 if rate > 10 else 0),
                        'request_rate': round(rate, 2),
                        'port_scan': 1 if port_count > 20 else 0,
                        'port_count': port_count,
                        'block_reason': block_reason,
                        'decision': decision, 'timestamp': time.strftime('%H:%M:%S'),
                        'raw_state': ','.join(map(str, state_raw[0]))
                    }
                    
                    if self.callback: self.callback(result)
                except Exception as e:
                    print(f"Error: {e}")

    def start(self, interface=None):
        self.running = True
        threading.Thread(target=self.analyze_traffic, daemon=True).start()
        
        if interface is None:
            import socket
            from scapy.arch.windows import get_windows_if_list
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                active_ip = s.getsockname()[0]
                s.close()
                for i in get_windows_if_list():
                    if active_ip in i.get('ips', []):
                        interface = i['name']
                        break
            except: pass
                
        print(f"[*] AI Sentinel Pro (10-Dim) Active on: {interface if interface else 'Default'}")
        sniff(iface=interface, prn=self.packet_callback, store=0)

    def stop(self): self.running = False
