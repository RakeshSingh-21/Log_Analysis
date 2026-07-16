from fastapi import WebSocket


class ConnectionManager:

    def __init__(self):

        self.connections = []

    async def connect(self, websocket: WebSocket):

        await websocket.accept()

        self.connections.append(websocket)

    def disconnect(self, websocket):

        if websocket in self.connections:

            self.connections.remove(websocket)

    async def broadcast(self, data):

        remove = []

        for connection in self.connections:

            try:

                await connection.send_json(data)

            except Exception:

                remove.append(connection)

        for item in remove:

            self.disconnect(item)


manager = ConnectionManager()