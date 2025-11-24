class ChatApp {
    constructor() {
        this.socket = null;
        this.currentUser = null;
        this.currentRoom = 'general';
        this.isConnected = false;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 5;
        
        this.initializeElements();
        this.setupEventListeners();
    }
    
    initializeElements() {
        this.connectionStatus = document.getElementById('connection-status');
        this.usernameInput = document.getElementById('username-input');
        this.connectBtn = document.getElementById('connect-btn');
        this.newRoomInput = document.getElementById('new-room-input');
        this.createRoomBtn = document.getElementById('create-room-btn');
        this.roomsList = document.getElementById('rooms-list');
        this.usersList = document.getElementById('users-list');
        this.userCount = document.getElementById('user-count');
        this.onlineCount = document.getElementById('online-count');
        this.currentRoomDisplay = document.getElementById('current-room');
        this.messagesList = document.getElementById('messages-list');
        this.messageInput = document.getElementById('message-input');
        this.sendBtn = document.getElementById('send-btn');
        this.welcomeMessage = document.getElementById('welcome-message');
    }
    
    setupEventListeners() {
        this.connectBtn.addEventListener('click', () => {
            if (!this.isConnected) {
                this.connect();
            } else {
                this.disconnect();
            }
        });
        
        this.createRoomBtn.addEventListener('click', () => {
            this.createRoom();
        });
        
        this.newRoomInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.createRoom();
            }
        });
        
        this.sendBtn.addEventListener('click', () => {
            this.sendMessage();
        });
        
        this.messageInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.sendMessage();
            }
        });
        
        this.roomsList.addEventListener('click', (e) => {
            const roomItem = e.target.closest('.room-item');
            if (roomItem) {
                this.joinRoom(roomItem.dataset.room);
            }
        });

        this.usernameInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && this.usernameInput.value.trim()) {
                this.connect();
            }
        });
    }
    
    connect() {
        const username = this.usernameInput.value.trim();
        if (!username) {
            this.showNotification('Por favor, ingresa un nombre de usuario', 'error');
            return;
        }
        
        if (username.length < 2) {
            this.showNotification('El nombre de usuario debe tener al menos 2 caracteres', 'error');
            return;
        }
        
        this.currentUser = username;
        this.updateConnectionStatus('connecting');
        
        console.log('🔗 Conectando al servidor...');
        
        // Conectar al mismo servidor (mismo puerto)
        // Como el frontend se sirve desde Flask, usamos el mismo host:puerto
        const serverUrl = window.location.origin;
        
        try {
            this.socket = io(serverUrl, {
                transports: ['websocket', 'polling'],
                timeout: 10000
            });
            
            this.setupSocketEvents();
        } catch (error) {
            console.error('❌ Error al conectar:', error);
            this.showNotification('Error de conexión: ' + error.message, 'error');
            this.updateConnectionStatus(false);
        }
    }
    
    setupSocketEvents() {
        this.socket.on('connect', () => {
            console.log('✅ Conectado al servidor');
            this.reconnectAttempts = 0;
            this.updateConnectionStatus(true);
            this.joinRoom('general');
        });
        
        this.socket.on('disconnect', (reason) => {
            console.log('❌ Desconectado del servidor:', reason);
            this.updateConnectionStatus(false);
        });
        
        this.socket.on('connect_error', (error) => {
            console.error('💥 Error de conexión:', error);
            this.reconnectAttempts++;
            
            if (this.reconnectAttempts <= this.maxReconnectAttempts) {
                this.showNotification(`Intentando reconectar... (${this.reconnectAttempts}/${this.maxReconnectAttempts})`, 'warning');
            } else {
                this.showNotification('No se pudo conectar al servidor.', 'error');
                this.updateConnectionStatus(false);
            }
        });
        
        this.socket.on('connected', (data) => {
            console.log('📨 Mensaje de bienvenida:', data);
        });
        
        this.socket.on('join_success', (data) => {
            console.log('🎯 Unido a sala:', data);
            this.currentRoom = data.room;
            this.updateRoomUI();
            this.updateUserCount(data.user_count);
            this.displayMessages(data.messages);
            this.welcomeMessage.style.display = 'none';
            this.showNotification(`Conectado a la sala: ${data.room}`, 'success');
        });
        
        this.socket.on('new_message', (message) => {
            this.displayMessage(message);
        });
        
        this.socket.on('room_event', (data) => {
            this.handleRoomEvent(data);
        });
        
        this.socket.on('room_created', (data) => {
            console.log('🏗️ Sala creada:', data);
            this.addRoomToList(data.room);
            this.newRoomInput.value = '';
            this.showNotification(`Sala "${data.room}" creada exitosamente`, 'success');
        });
        
        this.socket.on('error', (data) => {
            console.error('🚨 Error del servidor:', data);
            this.showNotification('Error: ' + data.message, 'error');
        });
        
        this.socket.on('message_sent', (data) => {
            console.log('📤 Mensaje enviado:', data);
        });
    }
    
    disconnect() {
        if (this.socket) {
            if (this.currentRoom) {
                this.socket.emit('leave_room', {
                    user_id: this.currentUser,
                    room: this.currentRoom
                });
            }
            
            this.socket.disconnect();
            this.socket = null;
        }
        this.updateConnectionStatus(false);
        this.currentUser = null;
        this.usernameInput.disabled = false;
        this.connectBtn.textContent = 'Conectar';
        this.messageInput.disabled = true;
        this.sendBtn.disabled = true;
        this.messagesList.innerHTML = '';
        this.usersList.innerHTML = '';
        this.userCount.textContent = '0';
        this.onlineCount.textContent = '0 usuarios';
        this.welcomeMessage.style.display = 'block';
        this.showNotification('Desconectado del servidor', 'info');
    }
    
    joinRoom(roomName) {
        if (!this.isConnected || !this.socket) {
            this.showNotification('Debes conectarte primero', 'warning');
            return;
        }
        
        if (this.currentRoom && this.currentRoom !== roomName) {
            this.socket.emit('leave_room', {
                user_id: this.currentUser,
                room: this.currentRoom
            });
        }
        
        this.socket.emit('join_room', {
            user_id: this.currentUser,
            username: this.currentUser,
            room: roomName
        });
        
        document.querySelectorAll('.room-item').forEach(item => {
            item.classList.remove('active');
        });
        
        const roomElement = document.querySelector(`[data-room="${roomName}"]`);
        if (roomElement) {
            roomElement.classList.add('active');
        }
    }
    
    createRoom() {
        if (!this.isConnected) {
            this.showNotification('Debes conectarte primero', 'warning');
            return;
        }
        
        const roomName = this.newRoomInput.value.trim();
        if (!roomName) {
            this.showNotification('Por favor, ingresa un nombre para la sala', 'error');
            return;
        }
        
        if (roomName.length < 2) {
            this.showNotification('El nombre de la sala debe tener al menos 2 caracteres', 'error');
            return;
        }
        
        if (!/^[a-zA-Z0-9_\- ]+$/.test(roomName)) {
            this.showNotification('El nombre de la sala solo puede contener letras, números, espacios, guiones y guiones bajos', 'error');
            return;
        }
        
        console.log('🏗️ Creando sala:', roomName);
        this.socket.emit('create_room', {
            room_name: roomName
        });
    }
    
    sendMessage() {
        const message = this.messageInput.value.trim();
        if (!message || !this.isConnected) return;
        
        this.socket.emit('send_message', {
            user_id: this.currentUser,
            username: this.currentUser,
            message: message,
            room: this.currentRoom
        });
        
        this.messageInput.value = '';
    }
    
    updateConnectionStatus(status) {
        if (status === 'connecting') {
            this.isConnected = false;
            this.connectionStatus.textContent = '🟡 Conectando...';
            this.connectionStatus.className = 'status connecting';
            this.connectBtn.disabled = true;
            this.connectBtn.textContent = 'Conectando...';
            return;
        }
        
        this.isConnected = status;
        this.connectionStatus.textContent = status ? '🟢 Conectado' : '🔴 Desconectado';
        this.connectionStatus.className = `status ${status ? 'connected' : 'disconnected'}`;
        
        if (status) {
            this.usernameInput.disabled = true;
            this.connectBtn.textContent = 'Desconectar';
            this.connectBtn.disabled = false;
            this.messageInput.disabled = false;
            this.sendBtn.disabled = false;
        } else {
            this.usernameInput.disabled = false;
            this.connectBtn.textContent = 'Conectar';
            this.connectBtn.disabled = false;
            this.messageInput.disabled = true;
            this.sendBtn.disabled = true;
        }
    }
    
    updateRoomUI() {
        this.currentRoomDisplay.textContent = `Sala: ${this.currentRoom}`;
    }
    
    updateUserCount(count) {
        this.userCount.textContent = count;
        this.onlineCount.textContent = `${count} usuario${count !== 1 ? 's' : ''}`;
    }
    
    displayMessages(messages) {
        this.messagesList.innerHTML = '';
        if (messages && messages.length > 0) {
            messages.forEach(message => {
                this.displayMessage(message);
            });
        }
        this.scrollToBottom();
    }
    
    displayMessage(message) {
        const li = document.createElement('li');
        const isOwnMessage = message.user_id === this.currentUser;
        
        li.className = `message ${isOwnMessage ? 'own' : 'other'}`;
        
        const header = document.createElement('div');
        header.className = 'message-header';
        header.innerHTML = `
            <span class="message-user">${message.username}</span>
            <span class="message-time">${new Date(message.timestamp * 1000).toLocaleTimeString()}</span>
        `;
        
        const content = document.createElement('div');
        content.className = 'message-content';
        content.textContent = message.message;
        
        li.appendChild(header);
        li.appendChild(content);
        
        this.messagesList.appendChild(li);
        this.scrollToBottom();
    }
    
    handleRoomEvent(event) {
        const li = document.createElement('li');
        li.className = 'message system';
        
        if (event.type === 'user_joined') {
            li.textContent = `🎉 ${event.username} se ha unido a la sala`;
            this.addUserToList(event.user_id, event.username);
        } else if (event.type === 'user_left') {
            li.textContent = `👋 ${event.user_id} ha dejado la sala`;
            this.removeUserFromList(event.user_id);
        }
        
        this.messagesList.appendChild(li);
        this.updateUserCount(event.user_count);
        this.scrollToBottom();
    }
    
    addUserToList(userId, username) {
        if (this.usersList.querySelector(`[data-user-id="${userId}"]`)) {
            return;
        }
        
        const li = document.createElement('li');
        li.className = 'user-item';
        li.textContent = username;
        li.dataset.userId = userId;
        this.usersList.appendChild(li);
    }
    
    removeUserFromList(userId) {
        const userElement = this.usersList.querySelector(`[data-user-id="${userId}"]`);
        if (userElement) {
            userElement.remove();
        }
    }
    
    addRoomToList(roomName) {
        if (this.roomsList.querySelector(`[data-room="${roomName}"]`)) {
            return;
        }
        
        const li = document.createElement('li');
        li.className = 'room-item';
        li.dataset.room = roomName;
        li.innerHTML = `
            <span class="room-icon">#</span>
            <span class="room-name">${roomName}</span>
            <span class="room-count">0</span>
        `;
        this.roomsList.appendChild(li);
    }
    
    scrollToBottom() {
        this.messagesList.scrollTop = this.messagesList.scrollHeight;
    }
    
    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.textContent = message;
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 12px 20px;
            border-radius: 8px;
            color: white;
            font-weight: bold;
            z-index: 1000;
            opacity: 0;
            transition: opacity 0.3s;
            ${type === 'error' ? 'background: #e74c3c;' : ''}
            ${type === 'success' ? 'background: #27ae60;' : ''}
            ${type === 'warning' ? 'background: #f39c12;' : ''}
            ${type === 'info' ? 'background: #3498db;' : ''}
        `;
        
        document.body.appendChild(notification);
        
        setTimeout(() => notification.style.opacity = '1', 10);
        
        setTimeout(() => {
            notification.style.opacity = '0';
            setTimeout(() => {
                if (notification.parentNode) {
                    notification.parentNode.removeChild(notification);
                }
            }, 300);
        }, 5000);
        
        console.log(`📢 ${type.toUpperCase()}: ${message}`);
    }
}

// Inicializar la aplicación
document.addEventListener('DOMContentLoaded', () => {
    new ChatApp();
    
    // Añadir estilos para las notificaciones
    const style = document.createElement('style');
    style.textContent = `
        .notification {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }
        .status.connecting {
            background: #f39c12 !important;
        }
    `;
    document.head.appendChild(style);
});