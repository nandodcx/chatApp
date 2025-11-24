import threading
from collections import defaultdict

class ConnectionManager:
    def __init__(self):
        self.connected_users = defaultdict(dict)
        self.lock = threading.Lock()
    
    def add_user(self, user_id, username, sid, room="general"):
        with self.lock:
            self.connected_users[room][user_id] = {
                'username': username,
                'sid': sid,
                'room': room
            }
        return True
    
    def remove_user(self, user_id, room="general"):
        with self.lock:
            if user_id in self.connected_users[room]:
                del self.connected_users[room][user_id]
                return True
        return False
    
    def get_users_in_room(self, room="general"):
        with self.lock:
            return list(self.connected_users[room].values())
    
    def get_user_count(self, room="general"):
        with self.lock:
            return len(self.connected_users[room])
    
    def user_exists(self, user_id, room="general"):
        with self.lock:
            return user_id in self.connected_users[room]