import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
import random
from collections import deque
import os

class DQNetwork(nn.Module):
    def __init__(self, state_dim, n_actions):
        super(DQNetwork, self).__init__()
        self.fc = nn.Sequential(
            nn.Linear(state_dim, 128),
            nn.ReLU(),
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Linear(64, n_actions)
        )

    def forward(self, x):
        return self.fc(x)

class DQNAgent:
    def __init__(self, state_dim, n_actions=2, lr=0.001, gamma=0.99, epsilon=1.0, epsilon_min=0.01, epsilon_decay=0.995):
        self.state_dim = state_dim
        self.n_actions = n_actions
        self.gamma = gamma
        self.epsilon = epsilon
        self.epsilon_min = epsilon_min
        self.epsilon_decay = epsilon_decay
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
        self.model = DQNetwork(state_dim, n_actions).to(self.device)
        self.target_model = DQNetwork(state_dim, n_actions).to(self.device)
        self.update_target_model()
        
        self.optimizer = optim.Adam(self.model.parameters(), lr=lr)
        self.memory = deque(maxlen=5000)
        self.batch_size = 64

    def update_target_model(self):
        self.target_model.load_state_dict(self.model.state_dict())

    def choose_action(self, state, train=True):
        if train and random.random() <= self.epsilon:
            return random.randrange(self.n_actions)
        
        state_t = torch.FloatTensor(state).unsqueeze(0).to(self.device)
        with torch.no_grad():
            q_values = self.model(state_t)
        return torch.argmax(q_values).item()

    def remember(self, state, action, reward, next_state, done):
        self.memory.append((state, action, reward, next_state, done))

    def train_step(self):
        if len(self.memory) < self.batch_size:
            return 0
        
        batch = random.sample(self.memory, self.batch_size)
        states, actions, rewards, next_states, dones = zip(*batch)
        
        states = torch.FloatTensor(states).to(self.device)
        actions = torch.LongTensor(actions).to(self.device)
        rewards = torch.FloatTensor(rewards).to(self.device)
        next_states = torch.FloatTensor(next_states).to(self.device)
        dones = torch.FloatTensor(dones).to(self.device)
        
        current_q = self.model(states).gather(1, actions.unsqueeze(1)).squeeze(1)
        next_q = self.target_model(next_states).max(1)[0]
        target_q = rewards + (1 - dones) * self.gamma * next_q
        
        loss = nn.MSELoss()(current_q, target_q)
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()
        
        if self.epsilon > self.epsilon_min:
            self.epsilon *= self.epsilon_decay
        return loss.item()

    def online_learn(self, state, wrong_action, correct_action):
        """Immediately adjust weights based on user feedback to learn from mistakes."""
        state_t = torch.FloatTensor(state).unsqueeze(0).to(self.device)
        
        # Forward pass
        self.optimizer.zero_grad()
        q_values = self.model(state_t)
        
        # Create a hard target to flip the decision
        target_q = q_values.clone().detach()
        target_q[0][wrong_action] -= 50.0   # Massive penalty for the mistake
        target_q[0][correct_action] += 50.0 # Massive reward for the correct action
        
        # Backpropagate immediately on this single critical sample
        loss = nn.MSELoss()(q_values, target_q)
        loss.backward()
        self.optimizer.step()
        
        self.update_target_model()
        self.save_model()
        return loss.item()

    def save_model(self, filepath="backend/models/dqn_intrusion.pt"):
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        torch.save(self.model.state_dict(), filepath)

    def load_model(self, filepath="backend/models/dqn_intrusion.pt"):
        if os.path.exists(filepath):
            self.model.load_state_dict(torch.load(filepath, map_location=self.device))
            self.update_target_model()
            return True
        return False
