# fcs_ws_hub.py
# Flight Control System - WebSocket Hub
# Manages station (plugin) and instructor (browser) WebSocket connections
# Routes telemetry from stations to instructors, commands from instructors to stations

import json
import time
import asyncio
import logging
from datetime import datetime
from typing import Dict, Optional
from fastapi import WebSocket, WebSocketDisconnect, Query

logger = logging.getLogger("fcs")


class StationConnection:
    """Represents a connected X-Plane station."""
    def __init__(self, ws: WebSocket, station_id: str):
        self.ws = ws
        self.station_id = station_id
        self.connected_at = datetime.now()
        self.last_seen = time.time()
        self.user_id = ""
        self.user_name = ""
        self.last_telemetry: Optional[dict] = None


class InstructorConnection:
    """Represents a connected instructor browser."""
    def __init__(self, ws: WebSocket, user_id: str = ""):
        self.ws = ws
        self.user_id = user_id
        self.connected_at = datetime.now()


class FCSHub:
    """Central hub for Flight Control System WebSocket connections."""

    def __init__(self):
        self.stations: Dict[str, StationConnection] = {}
        self.instructors: list[InstructorConnection] = []
        self._broadcast_task: Optional[asyncio.Task] = None

    async def start(self):
        """Start the periodic broadcast task."""
        self._broadcast_task = asyncio.create_task(self._broadcast_loop())
        logger.info("[FCS Hub] Started")

    async def stop(self):
        """Stop the broadcast task."""
        if self._broadcast_task:
            self._broadcast_task.cancel()
            try:
                await self._broadcast_task
            except asyncio.CancelledError:
                pass
        logger.info("[FCS Hub] Stopped")

    # ─────────────────────────────────────────
    # Station (Plugin) WebSocket Handler
    # ─────────────────────────────────────────
    async def handle_station(self, ws: WebSocket, station_id: str):
        """Handle a station WebSocket connection."""
        await ws.accept()
        conn = StationConnection(ws, station_id)
        self.stations[station_id] = conn
        logger.info(f"[FCS] Station {station_id} connected ({len(self.stations)} total)")

        # Notify instructors
        await self._notify_instructors({
            "type": "station_event",
            "station_id": station_id,
            "event": "connected",
            "ts": time.time()
        })

        try:
            while True:
                data = await ws.receive_text()
                msg = json.loads(data)
                msg_type = msg.get("type", "")

                if msg_type == "telemetry":
                    conn.last_telemetry = msg
                    conn.last_seen = time.time()
                    conn.user_id = msg.get("user_id", "")
                    conn.user_name = msg.get("user_name", "")

                elif msg_type == "cmd_ack":
                    # Forward ACK to instructors
                    await self._notify_instructors(msg)

        except WebSocketDisconnect:
            logger.info(f"[FCS] Station {station_id} disconnected")
        except Exception as e:
            logger.error(f"[FCS] Station {station_id} error: {e}")
        finally:
            if station_id in self.stations:
                del self.stations[station_id]

            await self._notify_instructors({
                "type": "station_event",
                "station_id": station_id,
                "event": "disconnected",
                "ts": time.time()
            })

    # ─────────────────────────────────────────
    # Instructor (Browser) WebSocket Handler
    # ─────────────────────────────────────────
    async def handle_instructor(self, ws: WebSocket, user_id: str = ""):
        """Handle an instructor WebSocket connection."""
        await ws.accept()
        conn = InstructorConnection(ws, user_id)
        self.instructors.append(conn)
        logger.info(f"[FCS] Instructor connected ({len(self.instructors)} total)")

        # Send current station list immediately
        await self._send_station_list(ws)

        try:
            while True:
                data = await ws.receive_text()
                msg = json.loads(data)
                msg_type = msg.get("type", "")

                if msg_type == "cmd":
                    target = msg.get("target", "")
                    if target == "ALL":
                        # Broadcast to all stations
                        for sid, station in self.stations.items():
                            try:
                                await station.ws.send_text(data)
                            except Exception:
                                pass
                    elif target in self.stations:
                        # Send to specific station
                        try:
                            await self.stations[target].ws.send_text(data)
                        except Exception as e:
                            logger.error(f"[FCS] Send to {target} failed: {e}")

        except WebSocketDisconnect:
            logger.info("[FCS] Instructor disconnected")
        except Exception as e:
            logger.error(f"[FCS] Instructor error: {e}")
        finally:
            if conn in self.instructors:
                self.instructors.remove(conn)

    # ─────────────────────────────────────────
    # Broadcast Loop (2Hz aggregated telemetry)
    # ─────────────────────────────────────────
    async def _broadcast_loop(self):
        """Periodically send aggregated telemetry to all instructors."""
        while True:
            try:
                await asyncio.sleep(0.5)  # 2 Hz

                if not self.instructors:
                    continue

                # Build aggregated update
                stations_data = {}
                for sid, conn in self.stations.items():
                    if conn.last_telemetry:
                        stations_data[sid] = conn.last_telemetry
                    else:
                        stations_data[sid] = {
                            "station_id": sid,
                            "user_id": conn.user_id,
                            "user_name": conn.user_name,
                            "status": "connected_no_data"
                        }

                update = {
                    "type": "stations_update",
                    "ts": time.time(),
                    "stations": stations_data
                }
                msg = json.dumps(update)

                # Send to all instructors
                dead = []
                for inst in self.instructors:
                    try:
                        await inst.ws.send_text(msg)
                    except Exception:
                        dead.append(inst)

                for inst in dead:
                    if inst in self.instructors:
                        self.instructors.remove(inst)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"[FCS] Broadcast error: {e}")
                await asyncio.sleep(1.0)

    # ─────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────
    async def _notify_instructors(self, msg: dict):
        """Send a message to all connected instructors."""
        data = json.dumps(msg)
        dead = []
        for inst in self.instructors:
            try:
                await inst.ws.send_text(data)
            except Exception:
                dead.append(inst)
        for inst in dead:
            if inst in self.instructors:
                self.instructors.remove(inst)

    async def _send_station_list(self, ws: WebSocket):
        """Send current station status to a newly connected instructor."""
        stations_data = {}
        for sid, conn in self.stations.items():
            stations_data[sid] = {
                "station_id": sid,
                "user_id": conn.user_id,
                "user_name": conn.user_name,
                "connected_at": conn.connected_at.isoformat(),
                "last_telemetry": conn.last_telemetry
            }
        msg = {
            "type": "stations_update",
            "ts": time.time(),
            "stations": stations_data
        }
        await ws.send_text(json.dumps(msg))

    def get_stations_status(self) -> list:
        """Get current station status for REST API."""
        result = []
        for sid in [f"SIM-{i:02d}" for i in range(1, 9)]:
            if sid in self.stations:
                conn = self.stations[sid]
                result.append({
                    "station_id": sid,
                    "status": "connected",
                    "user_id": conn.user_id,
                    "user_name": conn.user_name,
                    "connected_at": conn.connected_at.isoformat(),
                    "last_seen": conn.last_seen,
                })
            else:
                result.append({
                    "station_id": sid,
                    "status": "disconnected",
                    "user_id": "",
                    "user_name": "",
                })
        return result


# Global singleton
fcs_hub = FCSHub()
