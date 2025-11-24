import eventlet
eventlet.monkey_patch()

from flask import Flask, request, send_from_directory
from flask_socketio import SocketIO, emit, join_room, leave_room
import threading
from collections import defaultdict
import time
from threading import Lock
import socket

# Función para obtener IP local sin netifaces
def get_local_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except:
        return '127.0.0.1'

# Clases del manager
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

class EventRouter:
    def __init__(self, connection_manager, room_manager):
        self.connection_manager = connection_manager
        self.room_manager = room_manager
        self.user_message_count = {}
        self.message_lock = Lock()
        self.rate_limit = 5
    
    def can_send_message(self, user_id):
        current_time = time.time()
        with self.message_lock:
            if user_id not in self.user_message_count:
                self.user_message_count[user_id] = []
            
            self.user_message_count[user_id] = [
                ts for ts in self.user_message_count[user_id] 
                if current_time - ts < 1
            ]
            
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
        
        if not self.can_send_message(user_id):
            return {'success': False, 'error': 'Límite de tasa excedido'}
        
        if len(message) > 500:
            return {'success': False, 'error': 'Mensaje demasiado largo'}
        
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
        
        if room not in self.room_manager.get_room_list():
            self.room_manager.create_room(room)
        
        user_data = {
            'username': username,
            'sid': sid,
            'room': room
        }
        self.room_manager.add_user_to_room(room, user_id, user_data)
        self.connection_manager.add_user(user_id, username, sid, room)
        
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

# Configuración principal
app = Flask(__name__)
app.config['SECRET_KEY'] = 'clave_secreta_chat_app_2024'

# IMPORTANTE: Usar async_mode='threading' en lugar de 'eventlet' para Python 3.13
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Inicializar managers
connection_manager = ConnectionManager()
room_manager = RoomManager()
event_router = EventRouter(connection_manager, room_manager)

# Crear sala general por defecto
room_manager.create_room('general')

# Ruta principal - sirve el frontend
@app.route('/')
def serve_frontend():
    return send_from_directory('front', 'index.html')

# Servir archivos estáticos (CSS, JS)
@app.route('/<path:filename>')
def serve_static(filename):
    return send_from_directory('front', filename)

@app.route('/health')
def health_check():
    return {"status": "ok", "message": "Servidor funcionando"}

@app.route('/network')
def network_info():
    local_ip = get_local_ip()
    return f"""
    <h1>Información de Red</h1>
    <p>IP Local: {local_ip}</p>
    <p>Puerto: 5001</p>
    <p>Para conectar desde otros dispositivos usa:</p>
    <p><strong>http://{local_ip}:5001</strong></p>
    """

@socketio.on('connect')
def handle_connect():
    print(f'✅ Cliente conectado: {request.sid} desde {request.remote_addr}')
    emit('connected', {'message': 'Conectado al servidor de chat'})

@socketio.on('disconnect')
def handle_disconnect():
    print(f'❌ Cliente desconectado: {request.sid}')
    for room_name in room_manager.get_room_list():
        room_users = room_manager.rooms[room_name]['users']
        for user_id, user_data in list(room_users.items()):
            if user_data.get('sid') == request.sid:
                room_manager.remove_user_from_room(room_name, user_id)
                connection_manager.remove_user(user_id, room_name)
                emit('room_event', {
                    'type': 'user_left',
                    'user_id': user_id,
                    'user_count': len(room_manager.rooms[room_name]['users'])
                }, room=room_name)
                break

@socketio.on('join_room')
def handle_join_room(data):
    print(f'🎯 Uniéndose a sala: {data}')
    result = event_router.route_event('join_room', data, request.sid)
    
    if result['success']:
        join_room(result['room'])
        emit('join_success', {
            'room': result['room'],
            'user_count': result['user_count'],
            'messages': result['messages']
        })
        
        if result.get('broadcast'):
            emit('room_event', result['broadcast_data'], room=result['room'])
    else:
        emit('error', {'message': result['error']})

@socketio.on('leave_room')
def handle_leave_room(data):
    result = event_router.route_event('leave_room', data, request.sid)
    
    if result['success']:
        leave_room(result['room'])
        emit('leave_success', {'room': result['room']})
        
        if result.get('broadcast'):
            emit('room_event', result['broadcast_data'], room=result['room'])
    else:
        emit('error', {'message': result['error']})

@socketio.on('send_message')
def handle_send_message(data):
    result = event_router.route_event('message', data, request.sid)
    
    if result['success']:
        emit('message_sent', {'status': 'ok'})
        
        if result.get('broadcast'):
            emit('new_message', result['message'], room=result['room'])
    else:
        emit('error', {'message': result['error']})

@socketio.on('create_room')
def handle_create_room(data):
    print(f'🏗️ Creando sala: {data}')
    result = event_router.route_event('create_room', data, request.sid)
    
    if result['success']:
        emit('room_created', {'room': result['room']})
    else:
        emit('error', {'message': result['error']})

if __name__ == '__main__':
    # Obtener IP local
    local_ip = get_local_ip()
    
    # Usar puerto fijo 5001
    port = 5001
    
    print("🚀 Iniciando servidor de chat...")
    print(f"📍 Acceso local: http://localhost:{port}")
    print(f"🌐 Acceso desde red: http://{local_ip}:{port}")
    print(f"📱 Para conectar desde otros dispositivos usa: http://{local_ip}:{port}")
    print("🔧 Usando modo threading para Python 3.13")
    
    try:
        socketio.run(app, host='0.0.0.0', port=port, debug=True)
    except Exception as e:
        print(f"❌ Error al iniciar servidor: {e}")