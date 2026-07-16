from collections import deque


class DashboardState:
    def __init__(self):
        self.total_queries = 0
        self.total_logs = 0

        self.errors = 0
        self.warnings = 0
        self.info = 0
        self.debug = 0

        self.agents = {
            "Preprocessor": 0,
            "Analyzer": 0,
            "Recommendation": 0,
            "Summary": 0,
        }

        self.activity = deque(maxlen=20)

        self.clients = set()

    def add_log(self, level: str):
        """Update log statistics."""

        self.total_logs += 1

        level = level.upper()

        if level == "ERROR":
            self.errors += 1

        elif level in ("WARNING", "WARN"):
            self.warnings += 1

        elif level == "INFO":
            self.info += 1

        else:
            self.debug += 1

    def add_agent(self, agent: str):
        """Record agent execution."""

        if agent not in self.agents:
            self.agents[agent] = 0

        self.agents[agent] += 1

        from datetime import datetime

        self.activity.append({
            "time": datetime.now().strftime("%H:%M:%S"),
            "agent": agent
        })

    def to_dict(self):
        """Return dashboard data."""

        return {
            "total_queries": self.total_queries,
            "total_logs": self.total_logs,
            "errors": self.errors,
            "warnings": self.warnings,
            "info": self.info,
            "debug": self.debug,
            "agents": self.agents,
            "activity": list(self.activity)
        }


dashboard_state = DashboardState()


async def broadcast():
    """Broadcast dashboard data to all websocket clients."""

    data = dashboard_state.to_dict()

    dead_clients = []

    for client in dashboard_state.clients:
        try:
            await client.send_json(data)
        except Exception:
            dead_clients.append(client)

    for client in dead_clients:
        dashboard_state.clients.discard(client)