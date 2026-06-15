import os
import subprocess
import socket

class FirewallManager:
    def __init__(self):
        self.whitelist = {"127.0.0.1", "0.0.0.0"}
        self.add_local_ips()
        
    def add_local_ips(self):
        try:
            # Add current laptop IP to whitelist
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            self.whitelist.add(s.getsockname()[0])
            s.close()
        except:
            pass

    def block_ip(self, ip):
        if ip in self.whitelist:
            return False
            
        print(f"[!] FIREWALL: Attempting to block malicious IP: {ip}")
        
        # Rule name includes the IP for easy management/deletion later
        rule_name = f"AI_BLOCK_{ip.replace('.', '_')}"
        
        # Windows command to block IP at the firewall
        # dir=in (Block incoming), dir=out (Block outgoing)
        cmd = f'netsh advfirewall firewall add rule name="{rule_name}" dir=in action=block remoteip={ip}'
        
        try:
            # Run the command
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            
            if result.returncode == 0:
                print(f"[+] FIREWALL: Successfully blocked {ip}")
                return True
            else:
                if "already exists" in result.stderr.lower() or "already exists" in result.stdout.lower():
                    # If it's already blocked, that's fine
                    return True
                print(f"[-] FIREWALL ERROR: {result.stderr}")
                return False
        except Exception as e:
            print(f"[-] FIREWALL CRASH: {e}")
            return False

    def unblock_all(self):
        """Clean up all AI rules (Useful for resetting the system)."""
        print("[*] FIREWALL: Cleaning up all AI-generated blocks...")
        cmd = 'netsh advfirewall firewall delete rule name=all | findstr "AI_BLOCK"'
        subprocess.run(cmd, shell=True)
