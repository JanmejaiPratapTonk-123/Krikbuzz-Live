import logging
from typing import Optional

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.database import session_scope
from app.models.match import Match
from app.services.match_service import (
    ball_out_to_ws_event,
    get_balls_since,
    load_match_broadcast_meta,
)
from app.websocket.manager import ws_manager

logger = logging.getLogger(__name__)
router = APIRouter(tags=["websocket"])


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    matchId: str = Query(default="demo"),
    since: Optional[int] = Query(default=None, ge=0),
) -> None:
    """
    Live match WebSocket endpoint: /ws?matchId=<id>&since=<seq>
    Uses buffer-before-query + watermark deduplication for zero missed/duplicate deliveries.
    """
    async with session_scope() as session:
        match = await session.scalar(select(Match).where(Match.id == matchId))
        if match is None:
            await websocket.close(code=4404, reason="Match not found")
            return
        meta = await load_match_broadcast_meta(session, match)

    replaying = since is not None
    client = await ws_manager.register_client(
        websocket=websocket, match_id=matchId, replaying=replaying
    )

    try:
        if since is not None:
            client.last_sent_seq = since
            async with session_scope() as session:
                missed_balls = await get_balls_since(
                    session, match_id=matchId, since=since, limit=2000
                )
            replay_events = [
                ball_out_to_ws_event(
                    ball_out=b,
                    match_status=meta["status"],
                    target_runs=meta["target_runs"],
                    crr=meta["crr"],
                    rrr=meta["rrr"],
                    remaining_balls=meta["remaining_balls"],
                    batting_team_short=meta["batting_team_short"],
                    bowling_team_short=meta["bowling_team_short"],
                )
                for b in missed_balls
            ]
            await ws_manager.finish_replay(client, replay_events)

        # Keep socket alive and respond to client pings
        while not client.closed:
            msg = await websocket.receive_text()
            if msg == "ping":
                await ws_manager.broadcast_pong(client)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.debug("WebSocket closed (%s): %s", matchId, exc)
    finally:
        await ws_manager.unregister_client(client)
