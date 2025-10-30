# Blue/Green Deployment Runbook

## Alerts and Actions

### 🚨 FAILOVER DETECTED Alert
**Meaning**: Traffic has automatically switched from primary to backup pool
**Immediate Actions**:
1. Check primary pool container health: docker-compose ps app_blue
2. Inspect primary pool logs: docker-compose logs app_blue
3. Check if chaos mode is active: Verify /chaos/start wasn't accidentally triggered
4. Monitor if system stabilizes on backup pool

**Recovery**:
- If primary recovers, it will automatically resume traffic when healthy
- Manual intervention usually not required for recovery

### ⚠️ HIGH ERROR RATE Alert
**Meaning**: More than configured threshold of requests are returning 5xx errors
**Immediate Actions**:
1. Check current error rate in watcher logs
2. Inspect both pool containers: docker-compose logs app_blue app_green
3. Verify infrastructure resources (CPU, memory, disk)
4. Check for cascading failures

**Resolution**:
- Identify root cause of errors
- Consider manual failover if primary pool is unstable
- Scale resources if needed

## Maintenance Mode
To suppress alerts during planned maintenance:
1. Set ALERT_COOLDOWN_SEC=0 temporarily
2. Or stop the alert_watcher service: docker-compose stop alert_watcher

## Testing Procedures
### Chaos Testing:
# Induce errors on blue
curl -X POST http://localhost:8081/chaos/start?mode=error

# Verify failover and alerts
curl http://localhost:8080/version

# Stop chaos
curl -X POST http://localhost:8081/chaos/stop

## Monitoring Commands
# Check service status
docker-compose ps

# View watcher logs
docker-compose logs alert_watcher

# View nginx logs
docker-compose logs nginx

# View application logs
docker-compose logs app_blue
docker-compose logs app_green

# Check current traffic distribution
curl -s http://localhost:8080/version | grep -i pool
