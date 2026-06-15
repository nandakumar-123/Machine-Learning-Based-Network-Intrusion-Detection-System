import os
import sys

# Add backend to path
sys.path.append(os.path.join(os.getcwd(), 'backend'))

def main():
    # Check for Administrator privileges
    import ctypes
    is_admin = ctypes.windll.shell32.IsUserAnAdmin() != 0
    
    print("====================================================")
    print("🛡️  RL-Intrusion Response System Starting Up")
    if is_admin:
        print("✅ RUNNING AS ADMINISTRATOR (Firewall Active)")
    else:
        print("⚠️  NOT RUNNING AS ADMINISTRATOR (Simulation Only)")
    print("====================================================")
    
    # Check if model exists
    if not os.path.exists("backend/models/q_table.pkl"):
        print("\n[!] Q-table not found. Starting pre-training on UNSW-NB15 dataset...")
        from backend.train_on_dataset import train_dqn
        train_dqn()
        print("\n[✓] Pre-training complete.\n")
    
    print("[*] Launching Flask Dashboard and Network Monitor...")
    print("[*] Dashboard URL: http://localhost:5000")
    
    # Run the Flask app and start the monitor thread
    from backend.app import app, start_background_tasks
    start_background_tasks()
    app.run(host='0.0.0.0', port=5000, debug=False)

if __name__ == "__main__":
    main()
