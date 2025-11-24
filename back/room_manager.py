import threading
from collections import defaultdict

class RoomManager:
    def __init__(self):
        self.rooms = defaultdict(dict)
        self.lock = threading.Lock()
    
    def create_room(self, room_name):
        with self.lock:
            if room_name not in self.rooms:
                self.rooms[room_name] = {
                    'users': {},
                    'messages': []
                }
                return True
        return False
    
    def add_user_to_room(self, room_name, user_id, user_data):
        with self.lock:
            if room_name in self.rooms:
                self.rooms[room_name]['users'][user_id] = user_data
                return True
        return False
    
    def remove_user_from_room(self, room_name, user_id):
        with self.lock:
            if room_name in self.rooms and user_id in self.rooms[room_name]['users']:
                del self.rooms[room_name]['users'][user_id]
                return True
        return False
    
    def add_message_to_room(self, room_name, message):
        with self.lock:
            if room_name in self.rooms:
                self.rooms[room_name]['messages'].append(message)
                # Limitar historial a 100 mensajes
                if len(self.rooms[room_name]['messages']) > 100:
                    self.rooms[room_name]['messages'] = self.rooms[room_name]['messages'][-100:]
                return True
        return False
    
    def get_room_messages(self, room_name):
        with self.lock:
            if room_name in self.rooms:
                return self.rooms[room_name]['messages']
        return []
    
    def get_room_list(self):
        with self.lock:
            return list(self.rooms.keys())