import json
from flask import Flask, render_template, send_from_directory, request
from flask_socketio import SocketIO, emit, join_room, leave_room
import eventlet

# 替换Flask的WSGI服务器为eventlet
eventlet.monkey_patch()

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dai_p_secret_key'
socketio = SocketIO(app, async_mode='eventlet', cors_allowed_origins="*")

# 存储在线用户信息
online_users = {}
chat_room = 'main_room'

# 读取配置文件
with open('config.json', 'r', encoding='utf-8') as f:
    config = json.load(f)

@app.route('/')
def index():
    return render_template('login.html')

@app.route('/chat')
def chat():
    return render_template('chat.html')

@app.route('/static/<path:path>')
def send_static(path):
    return send_from_directory('static', path)

@app.route('/config.json')
def get_config():
    return send_static('config.json')

@socketio.on('connect')
def handle_connect():
    print('客户端已连接')

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    if sid in online_users:
        username = online_users[sid]
        del online_users[sid]
        leave_room(chat_room)
        # 通知其他用户有人离开
        emit('user_left', {'username': username, 'users': list(online_users.values())},
             room=chat_room, broadcast=True)
        print(f'用户 {username} 已离开')

@socketio.on('login')
def handle_login(data):
    username = data.get('username')
    sid = request.sid
    
    # 检查用户名是否已存在
    if username in online_users.values():
        emit('login_error', {'message': '用户名已存在，请选择其他昵称'})
        return
    
    # 存储用户信息
    online_users[sid] = username
    join_room(chat_room)
    
    # 通知用户登录成功
    emit('login_success', {'username': username})
    
    # 通知其他用户有人加入
    emit('user_joined', {'username': username, 'users': list(online_users.values())},
         room=chat_room, broadcast=True, include_self=False)
    
    print(f'用户 {username} 已加入')

@socketio.on('send_message')
def handle_message(data):
    sid = request.sid
    if sid not in online_users:
        return
    
    username = online_users[sid]
    message = data.get('message', '')
    
    # 处理@命令
    message_type = 'text'
    message_data = message
    
    # 检查是否包含@电影命令
    if message.startswith('@电影 '):
        message_type = 'movie'
        original_url = message[4:].strip()
        # 导入urllib.parse模块进行URL编码
        import urllib.parse
        # 使用指定的解析地址，并对原始URL进行编码
        encoded_url = urllib.parse.quote(original_url, safe='')
        movie_url = f"https://jx.m3u8.tv/jiexi/?url={encoded_url}"
        message_data = movie_url
        
    # 检查是否包含@川小农命令
    elif message.startswith('@川小农 '):
        message_type = 'ai_chat'
        query = message[4:].strip()
        message_data = query
        # 这里简化处理，实际应该调用大模型API
        ai_response = f"[AI回复] 您好，我是川小农，感谢您的提问。您可以继续与我交流！"
        emit('new_message', {
            'username': '川小农',
            'message': ai_response,
            'type': 'text',
            'timestamp': None
        }, room=chat_room)
    
    # 广播消息
    emit('new_message', {
        'username': username,
        'message': message_data,
        'type': message_type,
        'timestamp': None
    }, room=chat_room)

if __name__ == '__main__':
    host = config['app']['host']
    port = config['app']['port']
    print(f'服务器启动在 {host}:{port}')
    socketio.run(app, host=host, port=port, debug=True)