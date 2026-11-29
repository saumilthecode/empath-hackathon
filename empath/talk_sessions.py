"""In-memory dialogue for the wording and private-draft test fixtures."""

import re
import secrets
from threading import Lock
from time import monotonic
from unicodedata import category


MESSAGE_LIMIT = 400
IDLE_SECONDS = 30 * 60
HISTORY_LIMIT = 24
REQUEST_LIMIT = 96
REQUEST_ID = re.compile(r"[0-9a-f]{32}")


class TalkSessions:
    """Two participants for exercising dialogue without a browser."""

    def __init__(self):
        self.lock = Lock()
        self.participants = {}

    def _participant(self, token):
        if not isinstance(token, str) or len(token) != 48:
            raise ValueError("Open an active conversation.")
        entry = self.participants.get(token)
        if entry is None:
            return None
        room, _ = entry
        if room["expires"] <= monotonic():
            return None
        return entry

    def start(self):
        with self.lock:
            for token, (room, _) in tuple(self.participants.items()):
                if room["expires"] <= monotonic():
                    del self.participants[token]
            if len(self.participants) >= 80:
                raise ValueError("End another conversation before starting a new one.")
            first, second = secrets.token_hex(24), secrets.token_hex(24)
            room = {"tokens": (first, second), "messages": [], "requests": {},
                    "expires": monotonic() + IDLE_SECONDS}
            self.participants[first] = (room, 0)
            self.participants[second] = (room, 1)
            return {"token": first, "partner": second, **self._view(room, 0)}

    def action(self, token, action, *, text=None, message_id=None,
               request_id=None, reply_to=None):
        with self.lock:
            entry = self._participant(token)
            if not entry:
                return {"active": False, "messages": []}
            room, side = entry
            if action == "end":
                for participant in room["tokens"]:
                    del self.participants[participant]
                return {"active": False, "messages": []}
            messages = room["messages"]
            if action == "send":
                if not isinstance(text, str) or not 0 < len(text.strip()) <= MESSAGE_LIMIT:
                    raise ValueError(f"Write a message between 1 and {MESSAGE_LIMIT} characters.")
                if any(category(char) in ("Cc", "Cs") and char not in "\t\n\r" for char in text):
                    raise ValueError("Use text characters for your message.")
                self._send(room, side, text.strip(), request_id, reply_to)
            elif action == "confirm":
                message = next((item for item in messages if item["id"] == message_id), None)
                if not message:
                    raise ValueError("That message is no longer in this conversation.")
                if message["side"] == side:
                    raise ValueError("Choose a message from the other person.")
                message["confirmed"] = True
            if action in ("send", "confirm"):
                room["expires"] = monotonic() + IDLE_SECONDS
            return self._view(room, side)

    @staticmethod
    def _send(room, side, text, request_id, reply_to):
        if request_id is not None and (not isinstance(request_id, str) or not REQUEST_ID.fullmatch(request_id)):
            raise ValueError("This share request is invalid. Try sharing again.")
        requests = room["requests"]
        key = (side, request_id)
        if request_id is not None and key in requests:
            if requests[key] != (text, reply_to):
                raise ValueError("This request already shared different words. Review the draft again.")
            return
        messages = room["messages"]
        message = {"id": secrets.token_hex(12), "side": side, "text": text, "confirmed": False}
        if reply_to is not None:
            original = next((item for item in messages if item["id"] == reply_to and item["side"] != side), None)
            if not original:
                raise ValueError("The original is no longer available. Remove the reply link to share your words.")
            message["reply"] = {"id": original["id"], "text": original["text"]}
        messages.append(message)
        del messages[:-HISTORY_LIMIT]
        if request_id is not None:
            requests[key] = (text, reply_to)
            if len(requests) > REQUEST_LIMIT:
                del requests[next(iter(requests))]

    @staticmethod
    def _view(room, side):
        return {
            "active": True,
            "supports_replies": True,
            "messages": [
                {"id": item["id"], "mine": item["side"] == side, "text": item["text"],
                 "confirmed": item["confirmed"], **({"reply": item["reply"]} if "reply" in item else {})}
                for item in room["messages"]
            ],
        }
