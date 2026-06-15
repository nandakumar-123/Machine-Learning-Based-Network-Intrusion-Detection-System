import urllib.request
import json
import socket

_geo_cache = {}

def get_country(ip):
    # Skip local IPs
    if ip.startswith("10.") or ip.startswith("192.168.") or ip.startswith("127.") or ip.startswith("172."):
        return "Local Network"
        
    if ip in _geo_cache:
        return _geo_cache[ip]
    
    try:
        # Use ip-api.com (Free, no key needed for low volume)
        url = f"http://ip-api.com/json/{ip}?fields=status,country,countryCode"
        with urllib.request.urlopen(url, timeout=2) as response:
            data = json.loads(response.read().decode())
            if data.get("status") == "success":
                code = data.get('countryCode', '')
                # Convert country code to emoji flag
                flag = "".join(chr(ord(c) + 127397) for c in code.upper()) if len(code) == 2 else "🌐"
                country = f"{flag} {data.get('country')}"
                _geo_cache[ip] = country
                return country
    except:
        pass
        
    return "Unknown"
