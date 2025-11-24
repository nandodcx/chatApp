import time
from threading import Lock

class EventRouter:
    def __init__(self, connection_manager, room_manager):
        self.connection_manager = connection_manager
        self.room_manager = room_manager
        self.user_message_count = {}
        self.message_lock = Lock()
        self.rate_limit = 5  # mensajes por segundo
    
    def can_send_message(self, user_id):
        current_time = time.time()
        with self.message_lock:
            if user_id not in self.user_message_count:
                self.user_message_count[user_id] = []
            
            # Limpiar mensajes antiguos (más de 1 segundo)
            self.user_message_count[user_id] = [
                ts for ts in self.user_message_count[user_id] 
                if current_time - ts < 1
            ]
            
            # Verificar límite de tasa
            if len(self.user_message_count[user_id]) >= self.rate_limit:
                return False
            
            self.user_message_count[user_id].append(current_time)
            return True
    
    def route_event(self, event_type, data, sid):
        if event_type == 'message':
            return self.handle_message(data, sid)
        elif event_type == 'join_room':
            return self.handle_join_room(data, sid)
        elif event_type == 'leave_room':
            return self.handle_leave_room(data, sid)
        elif event_type == 'create_room':
            return self.handle_create_room(data, sid)
        else:
            return {'success': False, 'error': 'Tipo de evento desconocido'}
    
    def handle_message(self, data, sid):
        user_id = data.get('user_id')
        message = data.get('message')
        room = data.get('room', 'general')
        
        # Verificar límite de tasa
        if not self.can_send_message(user_id):
            return {'success': False, 'error': 'Límite de tasa excedido'}
        
        # Verificar longitud del mensaje
        if len(message) > 500:
            return {'success': False, 'error': 'Mensaje demasiado largo'}
        
        # Añadir mensaje a la sala
        message_data = {
            'user_id': user_id,
            'username': data.get('username'),
            'message': message,
            'timestamp': time.time(),
            'room': room
        }
        
        self.room_manager.add_message_to_room(room, message_data)
        
        return {
            'success': True, 
            'message': message_data,
            'broadcast': True,
            'room': room
        }
    
    def handle_join_room(self, data, sid):
        user_id = data.get('user_id')
        username = data.get('username')
        room = data.get('room', 'general')
        
        # Crear sala si no existe
        if room not in self.room_manager.get_room_list():
            self.room_manager.create_room(room)
        
        # Añadir usuario a la sala
        user_data = {
            'username': username,
            'sid': sid,
            'room': room
        }
        self.room_manager.add_user_to_room(room, user_id, user_data)
        self.connection_manager.add_user(user_id, username, sid, room)
        
        # Obtener historial de mensajes
        messages = self.room_manager.get_room_messages(room)
        
        return {
            'success': True,
            'room': room,
            'user_count': len(self.room_manager.rooms[room]['users']),
            'messages': messages,
            'broadcast': True,
            'broadcast_data': {
                'type': 'user_joined',
                'user_id': user_id,
                'username': username,
                'user_count': len(self.room_manager.rooms[room]['users'])
            }
        }
    
    def handle_leave_room(self, data, sid):
        user_id = data.get('user_id')
        room = data.get('room', 'general')
        
        self.room_manager.remove_user_from_room(room, user_id)
        self.connection_manager.remove_user(user_id, room)
        
        return {
            'success': True,
            'broadcast': True,
            'room': room,
            'broadcast_data': {
                'type': 'user_left',
                'user_id': user_id,
                'user_count': len(self.room_manager.rooms[room]['users'])
            }
        }
    
    def handle_create_room(self, data, sid):
        room_name = data.get('room_name')
        
        if self.room_manager.create_room(room_name):
            return {'success': True, 'room': room_name}
        else:
            return {'success': False, 'error': 'La sala ya existe'}