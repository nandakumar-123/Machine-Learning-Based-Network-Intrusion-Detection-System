import pandas as pd
import numpy as np
import torch
import os
import pickle
from rl_agent import DQNAgent
from sklearn.preprocessing import StandardScaler

# Define indices based on features.csv (0-indexed)
IDX_DUR = 6
IDX_SBYTES = 7
IDX_DBYTES = 8
IDX_STTL = 9
IDX_DTTL = 10
IDX_SPKTS = 16
IDX_DPKTS = 17
IDX_LABEL = 48

RAW_FILES = [
    'data/UNSW-NB15_1.csv',
    'data/UNSW-NB15_2.csv',
    'data/UNSW-NB15_3.csv',
    'data/UNSW-NB15_4.csv'
]

def load_and_preprocess_all():
    all_data = []
    
    print("Loading all raw dataset files...")
    for f in RAW_FILES:
        if not os.path.exists(f):
            print(f"Warning: {f} not found.")
            continue
        
        print(f"Processing {f}...")
        # Load only necessary columns to save memory
        # Note: rate is calculated
        cols = [IDX_DUR, IDX_SPKTS, IDX_DPKTS, IDX_SBYTES, IDX_DBYTES, IDX_STTL, IDX_DTTL, IDX_LABEL]
        try:
            # Use low_memory=False to avoid DtypeWarning
            df = pd.read_csv(f, header=None, usecols=cols, low_memory=False)
            
            # Rename columns for clarity
            df.columns = ['dur', 'sbytes', 'dbytes', 'sttl', 'dttl', 'spkts', 'dpkts', 'label']
            
            # Handle non-numeric garbage in raw files (if any)
            for col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
            
            df = df.dropna()
            
            # Calculate rate
            df['rate'] = (df['spkts'] + df['dpkts']) / (df['dur'] + 1e-6)
            
            # Reorder to match the 8-feature state: [dur, spkts, dpkts, sbytes, dbytes, rate, sttl, dttl]
            df = df[['dur', 'spkts', 'dpkts', 'sbytes', 'dbytes', 'rate', 'sttl', 'dttl', 'label']]
            
            all_data.append(df)
        except Exception as e:
            print(f"Error loading {f}: {e}")

    if not all_data:
        return None, None

    full_df = pd.concat(all_data, ignore_index=True)
    print(f"Total records combined: {len(full_df)}")
    
    X = full_df[['dur', 'spkts', 'dpkts', 'sbytes', 'dbytes', 'rate', 'sttl', 'dttl']].values
    y = full_df['label'].values
    
    # Scale
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # Save scaler
    os.makedirs("backend/models", exist_ok=True)
    with open("backend/models/scaler.pkl", "wb") as f:
        pickle.dump(scaler, f)
        
    return X_scaled, y

def train_massive():
    X, y = load_and_preprocess_all()
    if X is None:
        print("No data found to train.")
        return

    agent = DQNAgent(state_dim=8, n_actions=2)
    
    print(f"Starting Massive Training on {len(X)} samples...")
    
    # We'll use a large number of steps but maybe not every single sample if time is an issue
    # But for "all dataset", we'll go through it once.
    
    total_samples = len(X)
    correct = 0
    
    # Training Loop
    for i in range(total_samples):
        state = X[i]
        action = agent.choose_action(state)
        correct_action = int(y[i])
        
        reward = 10 if action == correct_action else -20
        agent.remember(state, action, reward, state, False)
        
        if action == correct_action:
            correct += 1
            
        if i % 128 == 0:
            agent.train_step()
            
        if i % 50000 == 0 and i > 0:
            print(f"Progress: {i}/{total_samples} | Acc: {correct/i:.2%} | Eps: {agent.epsilon:.3f}")
            agent.update_target_model()

    agent.save_model("backend/models/dqn_intrusion.pt")
    print("\n[OK] Massive Training complete on ALL datasets.")

if __name__ == "__main__":
    train_massive()
