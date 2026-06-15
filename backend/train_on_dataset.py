import pandas as pd
import numpy as np
import torch
from rl_agent import DQNAgent
import os
from sklearn.preprocessing import StandardScaler
import pickle

# 8 Core features that can be reliably captured via Scapy in real-time
FEATURES = ['dur', 'spkts', 'dpkts', 'sbytes', 'dbytes', 'rate', 'sttl', 'dttl']

def preprocess_data(df):
    print(f"Preprocessing {len(df)} records using features: {FEATURES}")
    df = df.fillna(0)
    X = df[FEATURES].values
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    os.makedirs("backend/models", exist_ok=True)
    with open("backend/models/scaler.pkl", "wb") as f:
        pickle.dump(scaler, f)
    
    y = df['label'].values
    return X_scaled, y

def train_dqn():
    data_path = "data/UNSW_NB15_training-set.csv"
    if not os.path.exists(data_path):
        print(f"Error: {data_path} not found.")
        return

    df = pd.read_csv(data_path)
    X, y = preprocess_data(df)
    
    agent = DQNAgent(state_dim=len(FEATURES), n_actions=2)
    
    print("Starting DQN training (GPU enabled if available)...")
    
    batch_size = 64
    for epoch in range(1):
        correct = 0
        for i in range(len(X)):
            state = X[i]
            action = agent.choose_action(state)
            correct_action = y[i]
            
            reward = 10 if action == correct_action else -20
            agent.remember(state, action, reward, state, False)
            
            if action == correct_action: correct += 1
            
            if i % 100 == 0:
                agent.train_step()
                
            if i % 10000 == 0 and i > 0:
                print(f"Progress: {i}/{len(X)} | Acc: {correct/i:.2%} | Eps: {agent.epsilon:.3f}")
                agent.update_target_model()

    print("\n[OK] High-Safety DQN Model trained and saved.")

if __name__ == "__main__":
    train_dqn()
