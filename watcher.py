#!/usr/bin/env python3
import os
import time
import re
import requests
import json
from datetime import datetime

class LogWatcher:
    def __init__(self):
        self.slack_webhook = os.getenv('SLACK_WEBHOOK_URL')
        self.error_threshold = float(os.getenv('ERROR_RATE_THRESHOLD', 2))
        self.window_size = int(os.getenv('WINDOW_SIZE', 200))
        self.cooldown = int(os.getenv('ALERT_COOLDOWN_SEC', 300))
        
        self.request_window = []
        self.last_pool = os.getenv('ACTIVE_POOL', 'blue')
        self.last_alert_time = 0
        self.last_failover_alert = 0
        
        print(f"🔧 Watcher Configuration:")
        print(f"   - Slack Webhook: {'✅ Set' if self.slack_webhook else '❌ Not set'}")
        print(f"   - Error Threshold: {self.error_threshold}%")
        print(f"   - Window Size: {self.window_size} requests")
        print(f"   - Cooldown: {self.cooldown}s")
        print(f"   - Initial Pool: {self.last_pool}")
        
    def parse_log_line(self, line):
        """Parse the custom nginx log format"""
        try:
            # Match our custom log format
            pattern = r'\[(.*?)\] (.*?) "(.*?)" (\d+) "(.*?)" ([\d.]+) ([\d.]+) "(.*?)" "(.*?)" "(.*?)" "(.*?)"'
            match = re.match(pattern, line)
            if match:
                return {
                    'timestamp': match.group(1),
                    'remote_addr': match.group(2),
                    'request': match.group(3),
                    'status': match.group(4),
                    'user_agent': match.group(5),
                    'request_time': float(match.group(6)),
                    'upstream_response_time': float(match.group(7)) if match.group(7) != '-' else 0,
                    'upstream_addr': match.group(8),
                    'pool': match.group(9) if match.group(9) != '-' else 'unknown',
                    'release_id': match.group(10) if match.group(10) != '-' else 'unknown',
                    'upstream_status': match.group(11) if match.group(11) != '-' else 'unknown'
                }
        except Exception as e:
            print(f"⚠️  Failed to parse log line: {e}")
        return None
    
    def calculate_error_rate(self):
        """Calculate current error rate in the window"""
        if not self.request_window:
            return 0.0
        
        error_count = sum(1 for req in self.request_window 
                         if req.get('upstream_status', '').startswith('5'))
        return (error_count / len(self.request_window)) * 100
    
    def send_slack_alert(self, message):
        """Send alert to Slack"""
        if not self.slack_webhook:
            print(f"📝 [NO-SLACK] {message}")
            return True  # Return True so we continue processing
            
        payload = {
            "text": message,
            "username": "Blue/Green Monitor",
            "icon_emoji": "🔄"
        }
        
        try:
            response = requests.post(
                self.slack_webhook,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            if response.status_code == 200:
                print(f"✅ [SLACK-SENT] {message}")
                return True
            else:
                print(f"❌ [SLACK-ERROR] HTTP {response.status_code}: {response.text}")
                return False
        except Exception as e:
            print(f"❌ [SLACK-FAILED] {e}")
            return False
    
    def check_failover(self, current_pool):
        """Check and alert on failover events"""
        if (current_pool and current_pool != self.last_pool and 
            current_pool in ['blue', 'green'] and self.last_pool in ['blue', 'green']):
            
            current_time = time.time()
            if current_time - self.last_failover_alert > self.cooldown:
                message = (f"🚨 FAILOVER DETECTED\n"
                          f"• From: {self.last_pool.upper()} → To: {current_pool.upper()}\n"
                          f"• Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                          f"• Action: Check primary pool health")
                
                print(f"🔄 Failover detected: {self.last_pool} → {current_pool}")
                
                if self.send_slack_alert(message):
                    self.last_failover_alert = current_time
                    self.last_pool = current_pool
                    return True
        return False
    
    def check_error_rate(self):
        """Check and alert on high error rates"""
        if len(self.request_window) < 10:  # Need minimum data
            return
            
        error_rate = self.calculate_error_rate()
        current_time = time.time()
        
        if error_rate > self.error_threshold and current_time - self.last_alert_time > self.cooldown:
            message = (f"⚠️ HIGH ERROR RATE\n"
                      f"• Current: {error_rate:.1f}% (Threshold: {self.error_threshold}%)\n"
                      f"• Window: {len(self.request_window)} requests\n"
                      f"• Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                      f"• Action: Investigate upstream services")
            
            print(f"📊 High error rate: {error_rate:.1f}%")
            
            if self.send_slack_alert(message):
                self.last_alert_time = current_time
    
    def watch_logs(self, log_file='/var/log/nginx/access.log'):
        """Main monitoring loop"""
        print(f"📊 Starting to monitor: {log_file}")
        
        # Wait for log file to exist
        while not os.path.exists(log_file):
            print(f"⏳ Waiting for log file: {log_file}")
            time.sleep(2)
        
        print("✅ Log file found. Starting real-time monitoring...")
        
        # Track file position
        file_position = 0
        
        while True:
            try:
                with open(log_file, 'r') as f:
                    # Seek to last position
                    f.seek(file_position)
                    
                    # Read new lines
                    new_lines = f.readlines()
                    file_position = f.tell()
                    
                    for line in new_lines:
                        line = line.strip()
                        if line:
                            parsed = self.parse_log_line(line)
                            if parsed:
                                # Add to rolling window
                                self.request_window.append(parsed)
                                if len(self.request_window) > self.window_size:
                                    self.request_window.pop(0)
                                
                                # Check for failover
                                self.check_failover(parsed['pool'])
                    
                    # Check error rate periodically
                    if len(new_lines) > 0 and len(self.request_window) >= 10:
                        self.check_error_rate()
                    
                    # Status update every 30 seconds
                    if int(time.time()) % 30 == 0:
                        print(f"📈 Status: {len(self.request_window)} requests monitored. "
                              f"Current pool: {self.last_pool}")
                
                time.sleep(1)
                
            except Exception as e:
                print(f"❌ Monitoring error: {e}")
                time.sleep(5)

if __name__ == "__main__":
    print("🚀 Starting Blue/Green Log Watcher")
    watcher = LogWatcher()
    watcher.watch_logs()
