import re
import secrets
from threading import Lock
from time import monotonic
from unicodedata import category


MESSAGE_LIMIT = 400
IDLE_SECONDS = 30 * 60
HISTORY_LIMIT = 24
INVITE_SECONDS = 120
REQUEST_LIMIT = 96
REQUEST_ID = re.compile(r"[0-9a-f]{32}")


class TalkSessions:
    """Two equivalent participants in a temporary, local conversation."""

    def __init__(self):
        self.lock = Lock()
        self.participants = {}
        self.invites = {}

    def _clear_invite(self, room):
        invite = room.pop("invite", None)
        if invite:
            self.invites.pop(invite, None)

    def _participant(self, token, companion):
        if not isinstance(token, str) or len(token) != 48:
            raise ValueError("Open an active conversation.")
        entry = self.participants.get(token)
        if entry is None:
            return None
        room, side = entry
        is_companion = side == 1 and room.get("companion", False)
        if is_companion != companion or room["expires"] <= monotonic():
            return None
        return entry

    def make_invite(self, token):
        with self.lock:
            entry = self._participant(token, companion=False)
            if not entry or entry[1] != 0:
                raise ValueError("Create the partner link from the host view.")
            room, _ = entry
            if room.get("second_seen"):
                raise ValueError("The other seat in this conversation is already in use.")
            self._clear_invite(room)
            invite = secrets.token_hex(24)
            room["invite"] = invite
            self.invites[invite] = (room, monotonic() + INVITE_SECONDS)
            return invite

    def revoke_invite(self, token, invite):
        with self.lock:
            entry = self._participant(token, companion=False)
            if entry and entry[1] == 0 and entry[0].get("invite") == invite:
                self._clear_invite(entry[0])

    def join(self, invite):
        if not isinstance(invite, str) or len(invite) != 48:
            raise ValueError("Ask the host for a new partner link.")
        with self.lock:
            entry = self.invites.get(invite)
            if not entry:
                raise ValueError("This link was used or replaced. Ask the host for a new link.")
            room, expires = entry
            self._clear_invite(room)
            if expires <= monotonic() or room["expires"] <= monotonic() or room.get("second_seen"):
                raise ValueError("This link expired or the other seat is in use. Ask the host for a new link.")
            first, second = room["tokens"]
            del self.participants[second]
            token = secrets.token_hex(24)
            room["tokens"] = (first, token)
            room["second_seen"] = room["companion"] = True
            self.participants[token] = (room, 1)
            return {"token": token, **self._view(room, 1)}

    def start(self):
        with self.lock:
            for token, (room, _) in tuple(self.participants.items()):
                if room["expires"] <= monotonic():
                    self._clear_invite(room)
                    del self.participants[token]
            if len(self.participants) >= 80:
                raise ValueError("End another conversation before starting a new one.")
            first, second = secrets.token_hex(24), secrets.token_hex(24)
            room = {"tokens": (first, second), "messages": [], "requests": {},
                    "expires": monotonic() + IDLE_SECONDS}
            self.participants[first] = (room, 0)
            self.participants[second] = (room, 1)
            return {"token": first, "partner": second, **self._view(room, 0)}

    def action(self, token, action, *, text=None, message_id=None, companion=False,
               request_id=None, reply_to=None):
        with self.lock:
            entry = self._participant(token, companion)
            if not entry:
                return {"active": False, "messages": []}
            room, side = entry
            if side == 1 and not room.get("second_seen"):
                room["second_seen"] = True
                self._clear_invite(room)
            if action == "end":
                self._clear_invite(room)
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
            "companion_joined": room.get("companion", False),
            "can_invite": side == 0 and not room.get("second_seen"),
            "supports_replies": True,
            "messages": [
                {"id": item["id"], "mine": item["side"] == side, "text": item["text"],
                 "confirmed": item["confirmed"], **({"reply": item["reply"]} if "reply" in item else {})}
                for item in room["messages"]
            ],
        }
